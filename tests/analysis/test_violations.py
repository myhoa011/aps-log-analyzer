"""Threshold violation segments (SPEC R7)."""

import numpy as np
import pandas as pd
import pytest

from aps_log_analyzer.analysis.violations import violations
from aps_log_analyzer.domain.thresholds import Threshold


def _series(values, step_s=10):
    t = pd.date_range("2026-01-01", periods=len(values), freq=f"{step_s}s").astype("datetime64[ms]")
    return pd.DataFrame({"time": t, "VL1N/V": values})


def test_violations_min_duration():
    df = _series([300, 250, 300, 250, 250, 250, 300, np.nan, 200])
    thr = Threshold("VL1N", "<", 260)
    v = violations(df, thr)
    assert v[["duration_s", "points"]].values.tolist() == [[0, 1], [20, 3], [0, 1]]
    assert v["extreme"].tolist() == [250, 250, 200]
    v10 = violations(df, Threshold("VL1N", "<", 260, min_duration_s=10))
    assert v10["duration_s"].tolist() == [20]


def test_violations_gt_and_missing_column():
    df = _series([1, 5, 6, 1])
    assert violations(df, Threshold("VL1N", ">", 4))["extreme"].tolist() == [6]
    assert violations(df, Threshold("Vdc", ">", 4)).empty
    with pytest.raises(ValueError):
        Threshold("VL1N", ">=", 4)
