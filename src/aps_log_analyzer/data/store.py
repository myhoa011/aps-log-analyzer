"""Kho dữ liệu: gom bảng của nhiều file, nhiều ngày, nhiều thiết bị.

Khóa: (serial, log_type, system). Lớp này không phụ thuộc giao diện.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Iterable

import pandas as pd

from aps_log_analyzer.config import param_name
from aps_log_analyzer.data.filenames import LogFileInfo, parse_log_filename
from aps_log_analyzer.data.reader import TIME_COL, ParsedLog, read_log

UNKNOWN_SERIAL = "(không rõ)"

Key = tuple[str, str, str]  # (serial, log_type, system)


@dataclass
class FileReport:
    info: LogFileInfo
    parsed: ParsedLog | None
    error: str | None = None


@dataclass
class DataStore:
    reports: list[FileReport] = field(default_factory=list)
    _parts: dict[Key, list[pd.DataFrame]] = field(default_factory=lambda: defaultdict(list))
    _cache: dict[Key, pd.DataFrame] = field(default_factory=dict)

    def add(self, info: LogFileInfo, parsed: ParsedLog) -> None:
        serial = info.serial or UNKNOWN_SERIAL
        for (log_type, system), df in parsed.tables.items():
            if len(df):
                self._parts[(serial, log_type, system)].append(df)
                self._cache.pop((serial, log_type, system), None)
        self.reports.append(FileReport(info, parsed))

    def load(self, files: Iterable[LogFileInfo | str],
             progress: Callable[[int, int, LogFileInfo], None] | None = None) -> None:
        """Đọc lần lượt các file. File đọc lỗi được ghi vào reports, không làm dừng cả quá trình."""
        items = [f if isinstance(f, LogFileInfo) else parse_log_filename(f) for f in files]
        for i, info in enumerate(items, 1):
            if progress:
                progress(i, len(items), info)
            try:
                self.add(info, read_log(info.path))
            except Exception as exc:  # file hỏng, không đọc được
                self.reports.append(FileReport(info, None, f"{type(exc).__name__}: {exc}"))

    # ---- truy vấn ----
    def keys(self) -> list[Key]:
        return sorted(self._parts)

    def serials(self) -> list[str]:
        return sorted({k[0] for k in self._parts})

    def log_types(self, serial: str) -> list[str]:
        return sorted({k[1] for k in self._parts if k[0] == serial})

    def systems(self, serial: str, log_type: str) -> list[str]:
        return sorted({k[2] for k in self._parts if k[0] == serial and k[1] == log_type})

    def table(self, serial: str, log_type: str, system: str) -> pd.DataFrame:
        """Bảng đã ghép theo thời gian. Giữ nguyên bản ghi trùng thời điểm, theo thứ tự trong file."""
        key = (serial, log_type, system)
        if key not in self._cache:
            parts = self._parts.get(key, [])
            if not parts:
                return pd.DataFrame(columns=[TIME_COL])
            df = pd.concat(parts, ignore_index=True) if len(parts) > 1 else parts[0].copy()
            df = df.sort_values(TIME_COL, kind="stable", ignore_index=True)
            df.attrs.update(serial=serial, log_type=log_type, system=system)
            self._cache[key] = df
        return self._cache[key]

    def time_extent(self, serial: str | None = None,
                    log_type: str | None = None) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
        """Thời điểm đầu và cuối có dữ liệu; lọc theo thiết bị và Log Type nếu có."""
        lo = hi = None
        for s, lt, sy in self._parts:
            if (serial is None or s == serial) and (log_type is None or lt == log_type):
                t = self.table(s, lt, sy)[TIME_COL]
                if len(t):
                    lo = t.iloc[0] if lo is None else min(lo, t.iloc[0])
                    hi = t.iloc[-1] if hi is None else max(hi, t.iloc[-1])
        return lo, hi

    def columns_by_log_type(self, serial: str | None = None) -> dict[str, list[str]]:
        """Tên thông số (bỏ đơn vị) có trong từng Log Type, gộp mọi System."""
        out: dict[str, set[str]] = defaultdict(set)
        for s, lt, sy in self._parts:
            if serial is None or s == serial:
                out[lt] |= {param_name(c) for c in self.table(s, lt, sy).columns if c != TIME_COL}
        return {lt: sorted(cols) for lt, cols in sorted(out.items())}

    # ---- thống kê ----
    @property
    def data_lines(self) -> int:
        return sum(r.parsed.data_lines for r in self.reports if r.parsed)

    @property
    def read_total(self) -> int:
        return sum(r.parsed.read_total for r in self.reports if r.parsed)

    @property
    def rejected_total(self) -> int:
        return sum(len(r.parsed.rejected) for r in self.reports if r.parsed)
