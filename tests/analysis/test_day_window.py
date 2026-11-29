"""Trục 'chỉ ban ngày' (bỏ 18:00 – 06:00)."""

import numpy as np
import pandas as pd

from aps_log_analyzer.analysis.day_window import DayWindow


def test_day_window_compress():
    w = DayWindow(6, 18)
    base = pd.Timestamp("2026-08-10").value / 1e9
    hours = np.array([2, 6, 12, 18, 23, 24 + 7, 24 + 17])  # giờ tính từ 00:00 ngày 10/08
    x = base + hours * 3600.0
    y = np.arange(len(x), dtype=float)
    cx, cy = w.compress(x, y)
    kept = cy[~np.isnan(cy)]
    assert kept.tolist() == [1, 2, 3, 5, 6]  # bỏ 02:00 và 23:00
    assert np.isnan(cy).sum() == 1  # ngắt đường giữa 2 ngày
    # 06:00 ngày 11/08 nằm ngay sau 18:00 ngày 10/08 trên trục nén
    d11_0600 = base + 30 * 3600.0
    assert w.to_compressed(d11_0600) - w.to_compressed(base + 18 * 3600.0) == 0
    assert abs(w.to_real(w.to_compressed(base + 12 * 3600.0)) - (base + 12 * 3600.0)) < 1e-6
