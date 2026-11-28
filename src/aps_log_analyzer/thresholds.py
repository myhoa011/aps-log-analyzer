"""Kiểm tra ngưỡng do người dùng cài (config/thresholds.json). App không tự đặt ngưỡng."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from aps_log_analyzer.config import load_json, param_name
from aps_log_analyzer.io.reader import TIME_COL

VIOLATION_COLUMNS = ["start", "end", "duration_s", "extreme", "points"]


@dataclass
class Threshold:
    parameter: str
    op: str  # "<" hoặc ">"
    value: float
    min_duration_s: float = 0.0
    log_type: str | None = None
    source: str = ""

    def __post_init__(self) -> None:
        if self.op not in ("<", ">"):
            raise ValueError(f"op phải là '<' hoặc '>', không phải {self.op!r}")


def load_thresholds(name: str = "thresholds.json") -> list[Threshold]:
    return [Threshold(**t) for t in load_json(name).get("thresholds", [])]


def save_thresholds(items: list[Threshold], name: str = "thresholds.json") -> None:
    """Ghi lại danh sách ngưỡng, giữ nguyên ghi chú '_note' của file."""
    import json
    from dataclasses import asdict

    from aps_log_analyzer.config import config_dir

    path = config_dir() / name
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data["thresholds"] = [asdict(t) for t in items]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def find_column(df: pd.DataFrame, parameter: str) -> str | None:
    return next((c for c in df.columns if c != TIME_COL and param_name(c) == parameter), None)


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
