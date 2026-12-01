"""User-defined thresholds: definition, load, save. The app never sets thresholds itself.

Defaults ship in resources/thresholds.json; thresholds saved from the app go to the user folder.

Finding violating segments lives in analysis/violations.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from aps_log_analyzer.config import load_json, migrate_legacy, param_name, save_user_json
from aps_log_analyzer.data.reader import TIME_COL


@dataclass
class Threshold:
    parameter: str
    op: str  # "<" or ">"
    value: float
    min_duration_s: float = 0.0
    log_type: str | None = None
    source: str = ""

    def __post_init__(self) -> None:
        if self.op not in ("<", ">"):
            raise ValueError(f"op must be '<' or '>', not {self.op!r}")


def load_thresholds(name: str = "thresholds.json") -> list[Threshold]:
    """Thresholds saved by the user, or the shipped defaults when the user has not saved any."""
    migrate_legacy(name)
    return [Threshold(**t) for t in load_json(name).get("thresholds", [])]


def save_thresholds(items: list[Threshold], name: str = "thresholds.json") -> None:
    """Save to the user folder (see config.user_dir), keeping the file's '_note'."""
    from dataclasses import asdict

    data = load_json(name)
    data["thresholds"] = [asdict(t) for t in items]
    save_user_json(name, data)


def find_column(df: pd.DataFrame, parameter: str) -> str | None:
    return next((c for c in df.columns if c != TIME_COL and param_name(c) == parameter), None)
