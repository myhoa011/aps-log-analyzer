"""Trục 'chỉ ban ngày': bỏ khung 18:00 → 06:00, các đoạn ban ngày nằm liền nhau (SPEC R5)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from aps_log_analyzer.analysis.series import DAY


@dataclass(frozen=True)
class DayWindow:
    """Ánh xạ thời gian thật <-> trục 'chỉ ban ngày' (bỏ khoảng start_h → end_h hôm sau ẩn đi).

    Ví dụ 06:00–18:00: mỗi ngày chiếm 12 giờ trên trục, các ngày nằm liền nhau.
    """

    start_h: float = 6.0
    end_h: float = 18.0

    @property
    def span(self) -> float:
        return (self.end_h - self.start_h) * 3600.0

    def compress(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Bỏ điểm ban đêm, dồn các ngày liền nhau, ngắt đường giữa các ngày."""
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
        """Vị trí (trên trục nén) của ranh giới giữa các ngày trong khoảng [x0, x1]."""
        first, last = int(np.floor(x0 / self.span)), int(np.floor(x1 / self.span))
        return [d * self.span for d in range(first + 1, last + 1)]
