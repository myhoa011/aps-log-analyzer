"""Trục x của biểu đồ: thời gian thật, 'chỉ ban ngày' và 0–24 giờ (so sánh ngày)."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg

from aps_log_analyzer.analysis import series as C
from aps_log_analyzer.analysis.day_window import DayWindow


class DayAxis(pg.AxisItem):
    """Trục cho chế độ 'bỏ ban đêm': giá trị là giây trên trục nén, nhãn là giờ thật."""

    def __init__(self, window: DayWindow, **kw):
        super().__init__("bottom", **kw)
        self.window = window

    def tickValues(self, minVal, maxVal, size):
        span = maxVal - minVal
        if span <= 0:
            return []
        steps = [60, 300, 600, 1800, 3600, 7200, 10800, 21600]
        target = span / max(size / 110.0, 1)
        step = next((s for s in steps if s >= target), steps[-1])
        start = np.ceil(minVal / step) * step
        ticks = list(np.arange(start, maxVal, step))
        return [(step, ticks)]

    def tickStrings(self, values, scale, spacing):
        out = []
        for v in values:
            t = C.from_seconds(self.window.to_real(v))
            out.append(t.strftime("%d/%m %H:%M") if (t.hour == int(self.window.start_h) and t.minute == 0)
                       else t.strftime("%H:%M"))
        return out


class TimeAxis(pg.DateAxisItem):
    """Trục thời gian thật, nhãn kiểu Việt Nam (11/08, 13:29), không dùng tên thứ tiếng Anh."""

    def __init__(self, **kw):
        super().__init__("bottom", utcOffset=0, **kw)

    def tickStrings(self, values, scale, spacing):
        out = []
        for v in values:
            t = C.from_seconds(v)
            if spacing >= 86400 or (t.hour == 0 and t.minute == 0 and t.second == 0):
                out.append(t.strftime("%d/%m"))
            elif spacing >= 60:
                out.append(t.strftime("%H:%M"))
            else:
                out.append(t.strftime("%H:%M:%S"))
        return out


class HourAxis(pg.AxisItem):
    """Trục 0–24 h cho chế độ so sánh ngày."""

    def tickStrings(self, values, scale, spacing):
        return [f"{int(v) % 24:02d}:{int(round((v % 1) * 60)) % 60:02d}" for v in values]
