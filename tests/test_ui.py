"""Test giao diện chạy không cần màn hình (Qt offscreen)."""

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aps_log_analyzer import events as E  # noqa: E402
from aps_log_analyzer.ui.main_window import MainWindow  # noqa: E402
from aps_log_analyzer.ui.table_model import format_number  # noqa: E402

SAMPLES = os.path.join(os.path.dirname(__file__), "..", "samples")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def loaded(app):
    win = MainWindow()
    win.load_page.set_folder(SAMPLES)
    win.load_page.btn_load.click()
    t0 = time.perf_counter()
    while win.result is None and time.perf_counter() - t0 < 60:
        app.processEvents()  # vòng lặp giao diện vẫn chạy trong lúc nạp
        time.sleep(0.01)
    assert win.result is not None, "Nạp dữ liệu quá 60 giây"
    return win


def test_device_list(loaded):
    lp = loaded.load_page
    assert lp.dev_list.count() == 1
    assert lp.date_from.date().toString("yyyy-MM-dd") == "2026-08-10"
    assert lp.date_to.date().toString("yyyy-MM-dd") == "2026-08-11"


def test_load_report(loaded):
    rep = loaded.load_page.report_model.frame
    assert rep["read"].sum() == 56603 + 38825
    assert rep["rejected"].sum() == 0
    assert "95,428" in loaded.load_page.status.text()


def test_pages_show_after_load(loaded):
    from aps_log_analyzer.ui.main_window import CHART, EVENTS, LOAD
    assert loaded.data_pages_visible()
    assert loaded.current_page == EVENTS  # nạp xong tự mở trang Sự kiện
    assert loaded.nav.count() == 3 and loaded.nav.currentRow() == 0
    assert loaded.side_serial.text() == "APS-000346"
    assert loaded.side_range.text() == "10/08 00:00 → 11/08 13:46"
    assert loaded.load_page.right_stack.currentIndex() == 1
    loaded.btn_change.click()  # "Đổi dữ liệu" quay lại màn hình nạp, không mục nào sáng
    assert loaded.current_page == LOAD and loaded.nav.currentRow() == -1
    assert loaded.pages[LOAD].header.title.text() == "Nạp dữ liệu"
    loaded.nav.setCurrentRow(1)
    assert loaded.current_page == CHART
    loaded.go(EVENTS)


def test_flow_starts_with_folder_only(app):
    from aps_log_analyzer.ui.main_window import LOAD
    win = MainWindow()
    lp = win.load_page
    assert win.result is None and win.current_page == LOAD
    assert not win.data_pages_visible()  # chưa nạp thì không có thanh bên trái
    assert win.pages[LOAD].header.title.text() == "APS Log Analyzer"
    assert not lp.started and lp.stage.currentWidget() is lp.welcome
    lp.set_folder(SAMPLES)  # chọn folder xong mới hiện thiết bị và ngày
    assert lp.started and lp.dev_list.count() == 1
    assert lp.right_stack.currentWidget() is lp.hint
    assert not win.data_pages_visible()


def test_events_filters(loaded):
    ep = loaded.events_page
    total = len(ep.all["APS-000346"])
    assert ep.model.rowCount() == total
    ep.search.setText("Driver L3")
    assert set(ep.model.frame["code"]) == {78}
    ep.search.setText("")
    for k, cb in ep.kind_boxes.items():
        cb.setChecked(k == E.WARNING)
    assert set(ep.model.frame["kind"]) == {E.WARNING}
    for cb in ep.kind_boxes.values():
        cb.setChecked(True)
    assert ep.model.rowCount() == total


def test_data_page(loaded):
    dp = loaded.data_page
    assert dp.log_type.currentText() == "APU Stat 10s"
    assert dp.system.currentText() == "APU 1"
    assert dp.model.rowCount() == 9168 + 5814
    titles = [dp.model.headerData(i, Qt.Horizontal) for i in range(dp.model.columnCount())]
    assert titles[:2] == ["Thời điểm", "VL1N (V)"]
    assert dp.model.data(dp.model.index(0, 0)) == "2026-08-10 00:00:00.000"
    assert dp.model.data(dp.model.index(0, 1)) == "382.1751"


def test_data_page_unit_fix(loaded):
    dp = loaded.data_page
    dp.log_type.setCurrentText("APU Ctrl Trig")
    titles = [dp.model.headerData(i, Qt.Horizontal) for i in range(dp.model.columnCount())]
    assert "IdcMax (A)" in titles  # trong log ghi sai là IdcMax/V


def test_format_number():
    assert format_number(50.0) == "50"
    assert format_number(7.822129e-05) == "7.822129e-05"
    assert format_number(15770338.0) == "15770338"
    assert format_number(float("nan")) == ""


def test_events_period_and_reset(loaded):
    ep = loaded.events_page
    t = ep.time
    total = len(ep.all["APS-000346"])
    assert [t.period.itemText(i) for i in range(t.period.count())] == ["Toàn bộ", "Ngày 10/08", "Ngày 11/08", "Tùy chọn"]
    t.period.setCurrentIndex(2)  # chỉ ngày 11/08
    assert set(ep.model.frame["time"].dt.day) == {11}
    assert t.from_date.date().toString("dd/MM/yyyy") == "11/08/2026"
    assert t.from_time.time().toString("HH:mm:ss") == "00:00:00"
    ep.search.setText("78")  # tìm theo mã
    assert set(ep.model.frame["code"]) == {78}
    assert ep.kind_boxes[E.ERROR].text().startswith("Lỗi  ")
    ep.btn_reset.click()
    assert t.period.currentText() == "Toàn bộ"
    assert ep.search.text() == ""
    assert ep.model.rowCount() == total


def test_events_custom_time(loaded):
    import pandas as pd
    from PySide6.QtCore import QDate, QTime
    ep = loaded.events_page
    ep.time.from_date.setDate(QDate(2026, 8, 11))
    ep.time.from_time.setTime(QTime(13, 29, 30))
    assert ep.time.period.currentText() == "Tùy chọn"
    assert ep.model.frame["time"].min() >= pd.Timestamp("2026-08-11 13:29:30")
    ep.btn_reset.click()


def test_events_empty_result_does_not_crash(loaded):
    ep = loaded.events_page
    ep.search.setText("không-có-chữ-này")
    assert ep.model.rowCount() == 0
    ep.search.setText("")
    for b in ep.kind_boxes.values():
        b.setChecked(False)
    assert ep.model.rowCount() == 0
    assert "Hiện 0" in ep.count.text()
    ep.btn_reset.click()
    assert ep.model.rowCount() == len(ep.all["APS-000346"])


def test_data_page_time_filter(loaded):
    from PySide6.QtCore import QTime
    dp = loaded.data_page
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


def test_format_times_empty():
    import numpy as np
    from aps_log_analyzer.ui.table_model import format_times
    assert len(format_times(np.array([], dtype="datetime64[ms]"))) == 0
