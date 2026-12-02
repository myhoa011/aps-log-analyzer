"""Reader for the inverter log CSV files (see "Log format" in the README).

Principles:
- Columns come from the schema line of each Log Type; no hard-coded column lists.
- Every data line is counted: read, or rejected with a reason.
  Invariant: sum(read_counts) + len(rejected) == data_lines.
- No rounding, no interpolation. Non-numeric values become NaN and are counted in bad_values.
"""

from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

TIME_COL = "time"
HEADER_PREFIX = "Log Type"
SCHEMA_MARKER = "TimeStamp"
MS_PREFIX = "Milliseconds"
TS_FORMAT = "%Y-%m-%d %H:%M:%S"

# Rejection reasons (shown to the user)
NO_SCHEMA = "Chưa có dòng khai báo cột cho Log Type này"
FIELD_COUNT = "Số cột không khớp khai báo"
BAD_TIMESTAMP = "Thời gian sai định dạng"
BAD_MS = "Mili giây sai định dạng"
TOO_SHORT = "Dòng có ít hơn 3 cột"


@dataclass
class RejectedLine:
    line_no: int
    reason: str
    text: str


@dataclass
class ParsedLog:
    path: Path
    encoding: str
    has_header: bool
    schemas: dict[str, list[str]]
    tables: dict[tuple[str, str], pd.DataFrame]
    data_lines: int
    read_counts: dict[tuple[str, str], int]
    rejected: list[RejectedLine] = field(default_factory=list)
    bad_values: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def read_total(self) -> int:
        return sum(self.read_counts.values())

    def rejected_by_reason(self) -> dict[str, int]:
        return dict(Counter(r.reason for r in self.rejected))


def decode(raw: bytes) -> tuple[str, str]:
    """Try UTF-8 first (almost never a false match), then CP1252, finally Latin-1 (never fails)."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc), ("utf-8" if enc == "utf-8-sig" else enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), "latin-1"


def _strip_trailing(row: list[str]) -> list[str]:
    end = len(row)
    while end and row[end - 1].strip() == "":
        end -= 1
    return row[:end]


def _unique(names: list[str]) -> list[str]:
    seen: Counter[str] = Counter()
    out = []
    for n in names:
        seen[n] += 1
        out.append(n if seen[n] == 1 else f"{n} ({seen[n]})")
    return out


def read_log(path: str | Path) -> ParsedLog:
    path = Path(path)
    text, encoding = decode(path.read_bytes())
    warnings: list[str] = []
    if encoding != "cp1252":
        warnings.append(f"File được đọc bằng encoding {encoding} (thông thường là cp1252)")

    schemas: dict[str, list[str]] = {}
    # (log_type, system) -> list of (line_no, timestamp text, ms text|None, values)
    buckets: dict[tuple[str, str], list[tuple[int, str, str | None, list[str]]]] = defaultdict(list)
    rejected: list[RejectedLine] = []
    data_lines = 0
    has_header = False

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";")
    for line_no, row in enumerate(reader, start=1):
        if not row or all(not c.strip() for c in row):
            continue
        first = row[0].strip()
        if not has_header and not schemas and not data_lines and first.startswith(HEADER_PREFIX):
            has_header = True
            continue
        if len(row) >= 3 and row[2].strip() == SCHEMA_MARKER:
            schemas[first] = _unique([c.strip() for c in _strip_trailing(row)[3:]])
            continue

        data_lines += 1
        row = _strip_trailing(row)
        raw_text = ";".join(row)[:300]
        if len(row) < 3:
            rejected.append(RejectedLine(line_no, TOO_SHORT, raw_text))
            continue
        cols = schemas.get(first)
        if cols is None:
            rejected.append(RejectedLine(line_no, NO_SCHEMA, raw_text))
            continue
        values = row[3:]
        if len(values) != len(cols):
            rejected.append(RejectedLine(line_no, f"{FIELD_COUNT} ({len(values)}/{len(cols)})", raw_text))
            continue
        ms = None
        if cols and cols[0].startswith(MS_PREFIX):
            ms, values = values[0].strip(), values[1:]
        buckets[(first, row[1].strip())].append((line_no, row[2].strip(), ms, values))

    if not has_header:
        warnings.append("Không thấy dòng tiêu đề 'Log Type;System;Time Stamp;...' ở đầu file")

    tables: dict[tuple[str, str], pd.DataFrame] = {}
    read_counts: dict[tuple[str, str], int] = {}
    bad_values = 0
    for key, items in buckets.items():
        cols = schemas[key[0]]
        has_ms = bool(cols) and cols[0].startswith(MS_PREFIX)
        value_cols = cols[1:] if has_ms else cols

        line_nos = np.array([it[0] for it in items])
        ts = pd.to_datetime(pd.Series([it[1] for it in items]), format=TS_FORMAT, errors="coerce")
        ok = ts.notna().to_numpy()
        if has_ms:
            ms = pd.to_numeric(pd.Series([it[2] for it in items]), errors="coerce")
            ms_ok = (ms.notna() & (ms >= 0) & (ms < 1000)).to_numpy()
            for k in np.flatnonzero(ok & ~ms_ok):
                rejected.append(RejectedLine(int(line_nos[k]), BAD_MS, ";".join([key[0], key[1], items[k][1], str(items[k][2])])))
            ts = ts + pd.to_timedelta(ms.fillna(0), unit="ms")
            ok_all = ok & ms_ok
        else:
            ok_all = ok
        for k in np.flatnonzero(~ok):
            rejected.append(RejectedLine(int(line_nos[k]), BAD_TIMESTAMP, ";".join([key[0], key[1], items[k][1]])))

        keep = np.flatnonzero(ok_all)
        raw = pd.DataFrame([items[k][3] for k in keep], columns=value_cols, dtype=object)
        df = pd.DataFrame({TIME_COL: ts.to_numpy()[keep].astype("datetime64[ms]")})
        for c in value_cols:
            s = raw[c].str.strip()
            num = pd.to_numeric(s, errors="coerce")
            bad_values += int((num.isna() & s.ne("") & s.notna()).sum())
            df[c] = num.astype("float64").to_numpy()
        df.attrs["log_type"], df.attrs["system"] = key
        tables[key] = df
        read_counts[key] = len(df)

    rejected.sort(key=lambda r: r.line_no)
    if bad_values:
        warnings.append(f"{bad_values} ô có giá trị không phải số, được để trống")
    return ParsedLog(path, encoding, has_header, schemas, tables, data_lines, read_counts,
                     rejected, bad_values, warnings)
