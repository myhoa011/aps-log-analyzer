"""Trang Bảng dữ liệu và model bảng."""

from PySide6.QtCore import Qt

from aps_log_analyzer.ui.common.table_model import format_number


def test_data_page(win):
    dp = win.data_page
    assert dp.log_type.currentText() == "APU Stat 10s"
    assert dp.system.currentText() == "APU 1"
    assert dp.model.rowCount() == 9168 + 5814
    titles = [dp.model.headerData(i, Qt.Horizontal) for i in range(dp.model.columnCount())]
    assert titles[:2] == ["Thời điểm", "VL1N (V)"]
    assert dp.model.data(dp.model.index(0, 0)) == "2026-08-10 00:00:00.000"
    assert dp.model.data(dp.model.index(0, 1)) == "382.1751"


def test_data_page_unit_fix(win):
    dp = win.data_page
    dp.log_type.setCurrentText("APU Ctrl Trig")
    titles = [dp.model.headerData(i, Qt.Horizontal) for i in range(dp.model.columnCount())]
    assert "IdcMax (A)" in titles  # trong log ghi sai là IdcMax/V


def test_data_page_time_filter(win):
    from PySide6.QtCore import QTime
    dp = win.data_page
    dp.log_type.setCurrentText("APU Stat 10s")
    dp.system.setCurrentText("APU 1")
    dp.time.period.setCurrentIndex(1)  # ngày 10/08
    assert dp.model.rowCount() == 9168
    dp.time.from_time.setTime(QTime(23, 59, 59))  # ngày 10/08 từ 23:59:59 → không còn dòng nào sau 23:59:50
    assert dp.time.is_custom
    assert dp.model.rowCount() == 0
    dp.log_type.setCurrentText("APU Stat 60s")  # đổi bảng vẫn giữ khoảng thời gian
    assert dp.time.is_custom and dp.system.currentText() == "APU 1"
    dp.btn_reset.click()
    assert dp.model.rowCount() == 1440 + 818
    dp.log_type.setCurrentText("APU Stat 10s")


def test_format_number():
    assert format_number(50.0) == "50"
    assert format_number(7.822129e-05) == "7.822129e-05"
    assert format_number(15770338.0) == "15770338"
    assert format_number(float("nan")) == ""


def test_format_times_empty():
    import numpy as np
    from aps_log_analyzer.ui.common.table_model import format_times
    assert len(format_times(np.array([], dtype="datetime64[ms]"))) == 0
