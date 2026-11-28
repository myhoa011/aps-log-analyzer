"""Cửa sổ chính: thanh điều hướng bên trái, nội dung bên phải.

Mọi trang đều bấm vào được ngay từ đầu; khi chưa nạp dữ liệu, trang hiện hướng dẫn thay vì bảng trống.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow,
                               QStackedWidget, QVBoxLayout, QWidget)

from aps_log_analyzer import __version__
from aps_log_analyzer.codes import CodeBook
from aps_log_analyzer.params import ParamBook
from aps_log_analyzer.ui.data_page import DataPage
from aps_log_analyzer.ui.events_page import EventsPage
from aps_log_analyzer.ui.load_page import LoadPage
from aps_log_analyzer.ui.widgets import EmptyState, PageHeader, icon
from aps_log_analyzer.ui.worker import LoadResult

APP_NAME = "APS Log Analyzer"
LOAD, EVENTS, CHART, DATA = range(4)


class Page(QWidget):
    """Một trang: tiêu đề + (màn hình trống | nội dung)."""

    def __init__(self, title: str, subtitle: str, content: QWidget, empty: QWidget | None):
        super().__init__()
        self.header = PageHeader(title, subtitle)
        self.stack = QStackedWidget()
        if empty is not None:
            self.stack.addWidget(empty)
        self.stack.addWidget(content)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(self.header)
        lay.addWidget(self.stack, 1)

    def show_content(self) -> None:
        self.stack.setCurrentIndex(self.stack.count() - 1)

    @property
    def has_content(self) -> bool:
        return self.stack.currentIndex() == self.stack.count() - 1


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1320, 820)
        self.book = CodeBook.load()
        self.params = ParamBook.load()
        self.result: LoadResult | None = None

        self.load_page = LoadPage(self.book)
        self.events_page = EventsPage()
        self.data_page = DataPage(self.params)
        go_load = lambda: self.go(LOAD)  # noqa: E731
        need_data = "Chưa có dữ liệu"
        need_text = "Hãy nạp dữ liệu trước."
        self.pages = [
            Page("Nạp dữ liệu", "Chọn folder log, thiết bị và khoảng ngày.", self.load_page, None),
            Page("Sự kiện", "Lỗi, cảnh báo và thay đổi trạng thái.",
                 self.events_page, EmptyState("empty-list", need_data, need_text,
                                              button="Đi tới Nạp dữ liệu", on_click=go_load)),
            Page("Biểu đồ", "Thông số theo thời gian.",
                 QWidget(), EmptyState("empty-chart", "Sắp có")),
            Page("Bảng dữ liệu", "Dữ liệu gốc theo Log Type và System.",
                 self.data_page, EmptyState("empty-list", need_data, need_text,
                                            button="Đi tới Nạp dữ liệu", on_click=go_load)),
        ]
        self.stack = QStackedWidget()
        for p in self.pages:
            self.stack.addWidget(p)

        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setIconSize(QSize(20, 20))
        for label, ic in (("Nạp dữ liệu", "folder-light"), ("Sự kiện", "events-light"),
                          ("Biểu đồ", "chart-light"), ("Bảng dữ liệu", "table-light")):
            item = QListWidgetItem(icon(ic), label)
            item.setSizeHint(QSize(0, 42))
            self.nav.addItem(item)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)

        brand = QLabel(APP_NAME)
        brand.setObjectName("brand")
        self.side_status = QLabel("Chưa nạp dữ liệu")
        self.side_status.setObjectName("sideStatus")
        self.side_status.setWordWrap(True)
        ver = QLabel(f"Phiên bản {__version__}")
        ver.setObjectName("brandSub")
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(230)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 20, 14, 16)
        sl.setSpacing(4)
        sl.addWidget(brand)
        sl.addSpacing(18)
        sl.addWidget(self.nav, 1)
        sl.addWidget(self.side_status)
        sl.addSpacing(6)
        sl.addWidget(ver)

        central = QWidget()
        cl = QHBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(side)
        cl.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.go(LOAD)

        self.load_page.loaded.connect(self.on_loaded)

    def go(self, index: int) -> None:
        self.nav.setCurrentRow(index)

    @property
    def current_page(self) -> int:
        return self.stack.currentIndex()

    def on_loaded(self, result: LoadResult) -> None:
        self.result = result
        self.events_page.set_events(result.events)
        self.data_page.set_store(result.store)
        self.pages[EVENTS].show_content()
        self.pages[DATA].show_content()
        s = result.store
        self.side_status.setText(f"Đang xem: {', '.join(s.serials())}\n{s.read_total:,} dòng · "
                                 f"{sum(len(e) for e in result.events.values()):,} sự kiện")
