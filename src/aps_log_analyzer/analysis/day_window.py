"""Daytime-only axis: hide 18:00 -> 06:00 so the daytime segments sit next to each other (SPEC R5)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from aps_log_analyzer.analysis.series import DAY


@dataclass(frozen=True)
class DayWindow:
    """Maps real time <-> the daytime-only axis (the span end_h -> start_h of the next day is hidden).

    Example 06:00-18:00: every day takes 12 hours on the axis and the days follow each other.
    """

    start_h: float = 6.0
    end_h: float = 18.0

    @property
    def span(self) -> float:
        return (self.end_h - self.start_h) * 3600.0

    def compress(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Drop night points, pack the days together and break the line between days."""
        if len(x) == 0:
            return x, y
        day = np.floor(x / DAY)
        sod = x - day * DAY
        lo, hi = self.start_h * 3600.0, self.end_h * 3600.0
        keep = (sod >= lo) & (sod <= hi)
        day, sod, y = day[keep], sod[keep], y[keep]
        cx = day * self.span + (sod - lo)
        if len(cx) < 2:
            return cx, y
        new_day = np.flatnonzero(np.diff(day) != 0)
        cx = np.insert(cx, new_day + 1, cx[new_day])
        y = np.insert(y.astype("float64"), new_day + 1, np.nan)
        return cx, y

    def to_real(self, cx: float) -> float:
        day = np.floor(cx / self.span)
        return float(day * DAY + self.start_h * 3600.0 + (cx - day * self.span))

    def to_compressed(self, x: float) -> float:
        day = np.floor(x / DAY)
        sod = min(max(x - day * DAY, self.start_h * 3600.0), self.end_h * 3600.0)
        return float(day * self.span + sod - self.start_h * 3600.0)

    def day_starts(self, x0: float, x1: float) -> list[float]:
        """Positions (on the compressed axis) of the day boundaries within [x0, x1]."""
        first, last = int(np.floor(x0 / self.span)), int(np.floor(x1 / self.span))
        return [d * self.span for d in range(first + 1, last + 1)]
