"""Ngưỡng do người dùng cài (config/thresholds.json): định nghĩa, đọc, ghi. App không tự đặt ngưỡng.

Việc tìm các đoạn vi phạm nằm ở analysis/violations.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from aps_log_analyzer.config import load_json, param_name
from aps_log_analyzer.data.reader import TIME_COL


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
