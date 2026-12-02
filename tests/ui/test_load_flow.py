"""Load flow: choose folder -> device, days -> load -> pages appear (real load via the button)."""

from pathlib import Path

import pytest

from aps_log_analyzer.ui.main_window import MainWindow

SAMPLES = str(Path(__file__).resolve().parents[2] / "samples")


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
    assert loaded.current_page == EVENTS  # the Events page opens after loading
    assert loaded.nav.count() == 3 and loaded.nav.currentRow() == 0
    assert loaded.side_serial.text() == "APS-000346"
    assert loaded.side_range.text() == "10/08 00:00 → 11/08 13:46"
    assert loaded.load_page.right_stack.currentIndex() == 1
    loaded.btn_change.click()  # "Đổi dữ liệu" (change data) returns to the load screen with nothing highlighted
    assert loaded.current_page == LOAD and loaded.nav.currentRow() == -1
    assert loaded.pages[LOAD].header.title.text() == "Nạp dữ liệu"
    loaded.nav.setCurrentRow(1)
    assert loaded.current_page == CHART
    loaded.go(EVENTS)


@pytest.mark.samples
def test_flow_starts_with_folder_only(app):
    from aps_log_analyzer.ui.main_window import LOAD
    win = MainWindow()
    lp = win.load_page
    assert win.result is None and win.current_page == LOAD
    assert not win.data_pages_visible()  # nothing loaded: no sidebar
    assert win.pages[LOAD].header.title.text() == "APS Log Analyzer"
    assert not lp.started and lp.stage.currentWidget() is lp.welcome
    lp.set_folder(SAMPLES)  # device and days appear only after choosing a folder
    assert lp.started and lp.dev_list.count() == 1
    assert lp.right_stack.currentWidget() is lp.hint
    assert not win.data_pages_visible()
