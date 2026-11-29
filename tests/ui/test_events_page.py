"""Trang Sự kiện: nối bộ lọc trên màn hình với view model."""

from aps_log_analyzer.analysis import events as E


def test_events_filters(win):
    ep = win.events_page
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


def test_events_period_and_reset(win):
    ep = win.events_page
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


def test_events_custom_time(win):
    import pandas as pd
    from PySide6.QtCore import QDate, QTime
    ep = win.events_page
    ep.time.from_date.setDate(QDate(2026, 8, 11))
    ep.time.from_time.setTime(QTime(13, 29, 30))
    assert ep.time.period.currentText() == "Tùy chọn"
    assert ep.model.frame["time"].min() >= pd.Timestamp("2026-08-11 13:29:30")
    ep.btn_reset.click()


def test_events_empty_result_does_not_crash(win):
    ep = win.events_page
    ep.search.setText("không-có-chữ-này")
    assert ep.model.rowCount() == 0
    ep.search.setText("")
    for b in ep.kind_boxes.values():
        b.setChecked(False)
    assert ep.model.rowCount() == 0
    assert "Hiện 0" in ep.count.text()
    ep.btn_reset.click()
    assert ep.model.rowCount() == len(ep.all["APS-000346"])
