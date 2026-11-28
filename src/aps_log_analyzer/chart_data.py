"""Chuẩn bị dữ liệu để vẽ (không phụ thuộc giao diện, kiểm thử được).

- Trục x là số giây (float). Thời điểm trong log là giờ Việt Nam, không có múi giờ, nên quy đổi
  coi như UTC để không bị lệch giờ khi hiển thị.
- Log định kỳ (10s, 60s): ngắt đường ở khoảng trống lớn hơn 3 lần chu kỳ ghi (SPEC R5).
- Log ghi khi thay đổi (Trig): vẽ bậc thang, giữ giá trị tới bản ghi kế tiếp (SPEC R5).
- Tùy chọn bỏ khung 18:00 → 06:00: các đoạn ban ngày nằm liền nhau trên trục (SPEC R5).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DAY = 86400.0
GAP_FACTOR = 3.0


def to_seconds(t: pd.Series | np.ndarray) -> np.ndarray:
    """datetime64 -> giây kể từ 1970-01-01 (giờ trong log, không đổi múi giờ)."""
    a = np.asarray(t, dtype="datetime64[ms]")
    return a.astype("int64") / 1000.0


def from_seconds(x: float) -> pd.Timestamp:
    return pd.Timestamp(int(round(x * 1000)), unit="ms")


def is_trig(log_type: str) -> bool:
    return log_type.strip().endswith("Trig")


def nominal_period(log_type: str) -> float | None:
    """Chu kỳ ghi theo tên Log Type ('APU Stat 10s' -> 10). None nếu là log ghi khi thay đổi."""
    last = log_type.strip().split()[-1].lower()
    if last.endswith("s") and last[:-1].isdigit():
        return float(last[:-1])
    return None


def break_gaps(x: np.ndarray, y: np.ndarray, max_gap: float) -> tuple[np.ndarray, np.ndarray]:
    """Chèn NaN vào chỗ hai điểm liên tiếp cách nhau hơn max_gap, để đường không nối qua."""
    if len(x) < 2:
        return x, y
    gaps = np.flatnonzero(np.diff(x) > max_gap)
    if not len(gaps):
        return x, y
    xi = np.insert(x, gaps + 1, x[gaps] + max_gap / 2)
    yi = np.insert(y.astype("float64"), gaps + 1, np.nan)
    return xi, yi


def to_steps(x: np.ndarray, y: np.ndarray, end: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Bậc thang: giữ y[i] từ x[i] tới x[i+1]. Điểm cuối kéo tới `end` nếu có."""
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
    """x (giây), y sẵn sàng để vẽ, đã xử lý khoảng trống hoặc bậc thang theo loại log."""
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


def time_of_day(x: np.ndarray) -> np.ndarray:
    """Giờ trong ngày (0–24) để chồng các ngày lên nhau (SPEC R6)."""
    return (x - np.floor(x / DAY) * DAY) / 3600.0


def nearest_value(x: np.ndarray, y: np.ndarray, at: float) -> float | None:
    """Giá trị tại vị trí con trỏ: điểm gần nhất phía trước (đúng với cả bậc thang)."""
    if len(x) == 0:
        return None
    i = int(np.searchsorted(x, at, side="right")) - 1
    if i < 0:
        return None
    v = y[i]
    return None if np.isnan(v) else float(v)
