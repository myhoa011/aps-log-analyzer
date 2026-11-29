"""Tìm các đoạn dữ liệu vi phạm ngưỡng (SPEC R7)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.domain.thresholds import Threshold, find_column

VIOLATION_COLUMNS = ["start", "end", "duration_s", "extreme", "points"]


def violations(df: pd.DataFrame, thr: Threshold) -> pd.DataFrame:
    """Các đoạn vi phạm liên tục: từ điểm vi phạm đầu tới điểm vi phạm cuối của mỗi đoạn.

    Một điểm vi phạm đơn lẻ có duration_s = 0, nên chỉ được tính khi min_duration_s = 0.
    Ô trống (NaN) không được tính là vi phạm.
    """
    col = find_column(df, thr.parameter)
    if col is None or df.empty:
        return pd.DataFrame(columns=VIOLATION_COLUMNS)
    v = df[col].to_numpy(dtype="float64")
    bad = (v < thr.value) if thr.op == "<" else (v > thr.value)
    bad &= ~np.isnan(v)
    if not bad.any():
        return pd.DataFrame(columns=VIOLATION_COLUMNS)
    edges = np.diff(np.concatenate(([0], bad.astype(np.int8), [0])))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    t = df[TIME_COL].to_numpy()
    rows = []
    for s, e in zip(starts, ends):
        dur = (t[e] - t[s]) / np.timedelta64(1, "ms") / 1000.0
        if dur >= thr.min_duration_s:
            seg = v[s : e + 1]
            rows.append((t[s], t[e], dur, seg.min() if thr.op == "<" else seg.max(), e - s + 1))
    return pd.DataFrame(rows, columns=VIOLATION_COLUMNS)
