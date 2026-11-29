"""Sinh dòng thời gian sự kiện từ các log Stat Trig.

Các ô Error1–8 / Warning1–8 là danh sách mã đang hoạt động (tối đa 8, theo thứ tự xảy ra),
nên sự kiện là phần khác nhau giữa 2 bản ghi liên tiếp, không phải giá trị của từng ô:
- mã có ở bản ghi sau mà không có ở bản ghi trước -> "Xuất hiện"
- mã có ở bản ghi trước mà không có ở bản ghi sau -> "Hết"
- OpState đổi giá trị -> "Đổi"
Bản ghi đầu tiên: các mã đang có được ghi "Đang có", OpState được ghi "Ban đầu".
"""

from __future__ import annotations

import math
import re

import pandas as pd

from aps_log_analyzer.config import param_name
from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.domain.codes import CodeBook, table_for

STATE, ERROR, WARNING = "Trạng thái", "Lỗi", "Cảnh báo"
APPEAR, CLEAR, CHANGE, INITIAL, PRESENT = "Xuất hiện", "Hết", "Đổi", "Ban đầu", "Đang có"
EVENT_COLUMNS = [TIME_COL, "system", "kind", "action", "code", "text"]

_ERR = re.compile(r"^(Error|Err)\d+$")
_WRN = re.compile(r"^Warning\d+$")


def _codes(row: tuple, idx: list[int]) -> list[int]:
    out = []
    for i in idx:
        v = row[i]
        if v is None or (isinstance(v, float) and math.isnan(v)) or v == 0:
            continue
        c = int(v)
        if c not in out:
            out.append(c)
    return out


def events_from_trig(df: pd.DataFrame, system: str, book: CodeBook) -> pd.DataFrame:
    cols = list(df.columns)
    names = [param_name(c) for c in cols]
    err_idx = [i for i, n in enumerate(names) if _ERR.match(n)]
    wrn_idx = [i for i, n in enumerate(names) if _WRN.match(n)]
    st_idx = names.index("OpState") if "OpState" in names else None
    t_idx = cols.index(TIME_COL)
    t_state, t_err, t_wrn = (table_for(system, k) for k in ("opstate", "error", "warning"))

    rows: list[tuple] = []
    prev_state = None
    prev = {ERROR: [], WARNING: []}
    first = True
    for rec in df.itertuples(index=False, name=None):
        t = rec[t_idx]
        if st_idx is not None:
            v = rec[st_idx]
            if not (isinstance(v, float) and math.isnan(v)):
                s = int(v)
                if first or s != prev_state:
                    text = book.describe(t_state, s)
                    if not first and prev_state is not None:
                        text = f"{book.describe(t_state, prev_state)} → {text}"
                    rows.append((t, system, STATE, INITIAL if first else CHANGE, s, text))
                    prev_state = s
        for kind, idx, table in ((ERROR, err_idx, t_err), (WARNING, wrn_idx, t_wrn)):
            if not idx:
                continue
            now = _codes(rec, idx)
            before = prev[kind]
            for c in now:
                if c not in before:
                    rows.append((t, system, kind, PRESENT if first else APPEAR, c, book.describe(table, c)))
            for c in before:
                if c not in now:
                    rows.append((t, system, kind, CLEAR, c, book.describe(table, c)))
            prev[kind] = now
        first = False
    return pd.DataFrame(rows, columns=EVENT_COLUMNS)


def events_for_device(store, serial: str, book: CodeBook) -> pd.DataFrame:
    """Sự kiện của mọi System của một thiết bị, sắp theo thời gian (giữ thứ tự gốc khi trùng thời điểm)."""
    parts = []
    for log_type in store.log_types(serial):
        if not log_type.endswith("Stat Trig"):
            continue
        for system in store.systems(serial, log_type):
            ev = events_from_trig(store.table(serial, log_type, system), system, book)
            if len(ev):
                parts.append(ev)
    if not parts:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    return pd.concat(parts, ignore_index=True).sort_values(TIME_COL, kind="stable", ignore_index=True)
