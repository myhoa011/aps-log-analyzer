"""Load screen and 'Đang xem' (currently viewing) box view model. No Qt needed."""

from datetime import date, timedelta

from aps_log_analyzer.viewmodels import load as vm
from aps_log_analyzer.viewmodels.load import LoadSummary


def test_report_frame(loaded_store):
    rep = vm.report_frame(loaded_store)
    assert list(rep.columns) == list(vm.REPORT_HEADERS)
    assert rep["read"].sum() == 56603 + 38825 and rep["rejected"].sum() == 0
    assert set(rep["encoding"]) == {"cp1252"}


def test_summary_texts(loaded_store, loaded_events):
    s = LoadSummary.of(loaded_store, loaded_events)
    assert s.cards == {"device": "APS-000346", "range": "10/08 00:00 → 11/08 13:46", "read": "95,428",
                       "rejected": "0", "events": "2,963"}
    assert s.status_text == "Đã nạp 2 file: đọc được 95,428 dòng, bị loại 0 dòng trên tổng 95,428 dòng dữ liệu."
    assert s.side_status == "95,428 dòng · 2,963 sự kiện"


def test_folder_and_days_text():
    assert vm.folder_text("D:/log", 5, 1, 0) == "D:/log  —  5 file log, 1 thiết bị"
    assert vm.folder_text("D:/log", 5, 1, 2).endswith("(bỏ qua 2 file tên sai mẫu)")
    assert vm.days_text([date(2026, 8, 10), date(2026, 8, 11)]) == "2 ngày: 10/08, 11/08"
    many = [date(2026, 1, 1) + timedelta(days=i) for i in range(40)]
    assert vm.days_text(many).startswith("40 ngày: 01/01") and vm.days_text(many).endswith(" …")
