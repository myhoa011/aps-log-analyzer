"""Chuẩn bị dữ liệu vẽ: trục giây, ngắt khoảng trống, bậc thang (SPEC R5)."""

import numpy as np
import pandas as pd

from aps_log_analyzer.analysis import series as C


def test_to_seconds_roundtrip():
    t = pd.Series(pd.to_datetime(["2026-08-11 13:29:32.389"]).astype("datetime64[ms]"))
    x = C.to_seconds(t)
    assert C.from_seconds(x[0]) == pd.Timestamp("2026-08-11 13:29:32.389")


def test_nominal_period():
    assert C.nominal_period("APU Stat 10s") == 10
    assert C.nominal_period("APS Stat 60s") == 60
    assert C.nominal_period("APU Stat Trig") is None
    assert C.is_trig("APU Ctrl Trig") and not C.is_trig("APU Stat 10s")


def test_break_gaps():
    x = np.array([0, 10, 20, 100, 110.0])
    y = np.array([1, 2, 3, 4, 5.0])
    xb, yb = C.break_gaps(x, y, 30)
    assert len(xb) == 6
    assert np.isnan(yb[3]) and 20 < xb[3] < 100
    assert np.array_equal(yb[[0, 1, 2, 4, 5]], y)


def test_to_steps_holds_value_until_next_record():
    x = np.array([0, 10, 30.0])
    y = np.array([50, 3020, 50.0])
    xs, ys = C.to_steps(x, y, end=40)
    assert xs.tolist() == [0, 10, 10, 30, 30, 40]
    assert ys.tolist() == [50, 50, 3020, 3020, 50, 50]


def test_series_xy_trig_vs_periodic():
    t = pd.to_datetime(["2026-01-01 00:00:00", "2026-01-01 00:00:10", "2026-01-01 00:05:00"]).astype("datetime64[ms]")
    df = pd.DataFrame({"time": t, "v": [1.0, 2.0, 3.0]})
    x, y = C.series_xy(df, "v", "APU Stat 10s")
    assert np.isnan(y).sum() == 1  # khoảng trống 290 s > 30 s bị ngắt
    x, y = C.series_xy(df, "v", "APU Stat Trig")
    assert not np.isnan(y).any() and len(x) == 5


def test_time_of_day_and_nearest():
    base = pd.Timestamp("2026-08-11").value / 1e9
    assert C.time_of_day(np.array([base + 13.5 * 3600]))[0] == 13.5
    x = np.array([0, 10, 20.0])
    y = np.array([1, np.nan, 3.0])
    assert C.nearest_value(x, y, 5) == 1
    assert C.nearest_value(x, y, 15) is None
    assert C.nearest_value(x, y, -1) is None
