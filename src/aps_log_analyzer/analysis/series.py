"""Prepare data for plotting (UI independent, testable).

- The x axis is seconds (float). Log timestamps are Vietnam local time without a time zone, so they are
  treated as UTC to avoid any shift when displayed.
- Periodic logs (10s, 60s): break the line at gaps longer than 3x the logging period (SPEC R5).
- Change-triggered logs (Trig): draw steps, holding each value until the next record (SPEC R5).
- The daytime-only axis (hide 18:00 -> 06:00) lives in analysis/day_window.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DAY = 86400.0
GAP_FACTOR = 3.0


def to_seconds(t: pd.Series | np.ndarray) -> np.ndarray:
    """datetime64 -> seconds since 1970-01-01 (log local time, no time zone conversion)."""
    a = np.asarray(t, dtype="datetime64[ms]")
    return a.astype("int64") / 1000.0


def from_seconds(x: float) -> pd.Timestamp:
    return pd.Timestamp(int(round(x * 1000)), unit="ms")


def is_trig(log_type: str) -> bool:
    return log_type.strip().endswith("Trig")


def nominal_period(log_type: str) -> float | None:
    """Logging period from the Log Type name ('APU Stat 10s' -> 10). None for change-triggered logs."""
    last = log_type.strip().split()[-1].lower()
    if last.endswith("s") and last[:-1].isdigit():
        return float(last[:-1])
    return None


def break_gaps(x: np.ndarray, y: np.ndarray, max_gap: float) -> tuple[np.ndarray, np.ndarray]:
    """Insert NaN where two consecutive points are more than max_gap apart so the line is not joined."""
    if len(x) < 2:
        return x, y
    gaps = np.flatnonzero(np.diff(x) > max_gap)
    if not len(gaps):
        return x, y
    xi = np.insert(x, gaps + 1, x[gaps] + max_gap / 2)
    yi = np.insert(y.astype("float64"), gaps + 1, np.nan)
    return xi, yi


def to_steps(x: np.ndarray, y: np.ndarray, end: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Steps: hold y[i] from x[i] to x[i+1]. The last point extends to `end` if given."""
    n = len(x)
    if n == 0:
        return x, y
    xs = np.empty(2 * n - 1 + (1 if end is not None else 0))
    ys = np.empty_like(xs)
    xs[0::2][:n] = x
    ys[0::2][:n] = y
    if n > 1:
        xs[1:2 * n - 1:2] = x[1:]
        ys[1:2 * n - 1:2] = y[:-1]
    if end is not None:
        xs[-1] = max(end, x[-1])
        ys[-1] = y[-1]
    return xs, ys


def series_xy(df: pd.DataFrame, column: str, log_type: str, time_col: str = "time",
              end: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """x (seconds), y ready to plot, with gaps or steps handled according to the log type."""
    x = to_seconds(df[time_col])
    y = df[column].to_numpy(dtype="float64")
    ok = ~np.isnan(y)
    x, y = x[ok], y[ok]
    if is_trig(log_type):
        return to_steps(x, y, end)
    period = nominal_period(log_type)
    if period is None and len(x) > 1:
        period = float(np.median(np.diff(x)))
    return break_gaps(x, y, GAP_FACTOR * (period or 1.0))


def time_of_day(x: np.ndarray) -> np.ndarray:
    """Hour of day (0-24) used to overlay days (SPEC R6)."""
    return (x - np.floor(x / DAY) * DAY) / 3600.0


def nearest_value(x: np.ndarray, y: np.ndarray, at: float) -> float | None:
    """Value at the cursor: the nearest point at or before it (also correct for steps)."""
    if len(x) == 0:
        return None
    i = int(np.searchsorted(x, at, side="right")) - 1
    if i < 0:
        return None
    v = y[i]
    return None if np.isnan(v) else float(v)
