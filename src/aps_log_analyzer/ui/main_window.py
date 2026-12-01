"""Main window.

Before data is loaded: only the load screen, filling the whole window.
After loading: the sidebar shows Events, Chart and Data, the dataset being viewed
and a "Change data" button that returns to the load screen.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from aps_log_analyzer import __version__
from aps_log_analyzer.domain.codes import CodeBook
from aps_log_analyzer.domain.params import ParamBook
from aps_log_analyzer.ui.common.update_dialogs import UpdateController
from aps_log_analyzer.ui.common.widgets import PageHeader, icon
from aps_log_analyzer.ui.common.workers import LoadResult
from aps_log_analyzer.ui.pages.chart.page import ChartPage
from aps_log_analyzer.ui.pages.data_page import DataPage
from aps_log_analyzer.ui.pages.events_page import EventsPage
from aps_log_analyzer.ui.pages.load_page import LoadPage
from aps_log_analyzer.ui.pages.threshold_dialog import ThresholdDialog
from aps_log_analyzer.viewmodels.load import LoadSummary

APP_NAME = "APS Log Analyzer"
LOAD, EVENTS, CHART, DATA = range(4)


class Page(QWidget):
    """A page: header + content."""

    def __init__(self, title: str, subtitle: str, content: QWidget):
        super().__init__()
        self.header = PageHeader(title, subtitle)
        self.content = content
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 16)
        lay.setSpacing(8)
        lay.addWidget(self.header)
        lay.addWidget(content, 1)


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
        self.chart_page = ChartPage(self.params)
        # The data pages only appear in the sidebar once data is loaded
        self.pages = [
            Page("Nạp dữ liệu", "Chọn folder log, thiết bị và khoảng ngày.", self.load_page),
            Page("Sự kiện", "Lỗi, cảnh báo và thay đổi trạng thái.", self.events_page),
            Page("Biểu đồ", "Thông số theo thời gian, so sánh các APU và các ngày.", self.chart_page),
            Page("Bảng dữ liệu", "Dữ liệu gốc theo Log Type và System.", self.data_page),
        ]
        self.stack = QStackedWidget()
        for p in self.pages:
            self.stack.addWidget(p)

        # The sidebar lists only the data pages; reloading is the "Change data" button at the bottom
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setIconSize(QSize(20, 20))
        for label, ic in (("Sự kiện", "events-light"), ("Biểu đồ", "chart-light"),
                          ("Bảng dữ liệu", "table-light")):
            item = QListWidgetItem(icon(ic), label)
            item.setSizeHint(QSize(0, 42))
            self.nav.addItem(item)
        self.nav.currentRowChanged.connect(self._nav_changed)

        brand = QLabel(APP_NAME)
        brand.setObjectName("brand")
        cap = QLabel("ĐANG XEM")
        cap.setObjectName("sideCap")
        self.side_serial = QLabel("")
        self.side_serial.setObjectName("sideSerial")
        self.side_range = QLabel("")
        self.side_range.setObjectName("sideMeta")
        self.side_status = QLabel("")
        self.side_status.setObjectName("sideMeta")
        self.btn_change = QPushButton("Đổi dữ liệu")
        self.btn_change.setObjectName("sideButton")
        self.btn_change.setCursor(Qt.PointingHandCursor)
        self.btn_change.setToolTip("Chọn folder, thiết bị hoặc khoảng ngày khác")
        self.btn_change.clicked.connect(lambda: self.go(LOAD))
        data_box = QFrame()
        data_box.setObjectName("sideData")
        dl = QVBoxLayout(data_box)
        dl.setContentsMargins(12, 10, 12, 12)
        dl.setSpacing(2)
        for w in (cap, self.side_serial, self.side_range, self.side_status):
            dl.addWidget(w)
        dl.addSpacing(8)
        dl.addWidget(self.btn_change)
        ver = QLabel(f"Phiên bản {__version__}")
        ver.setObjectName("brandSub")
        self.updates = UpdateController(self)
        self.btn_update = QPushButton("Kiểm tra cập nhật")
        self.btn_update.setObjectName("sideLink")
        self.btn_update.setCursor(Qt.PointingHandCursor)
        self.btn_update.clicked.connect(lambda: self.updates.check(silent=False))
        ver_row = QHBoxLayout()
        ver_row.setContentsMargins(0, 0, 0, 0)
        ver_row.addWidget(ver)
        ver_row.addStretch()
        ver_row.addWidget(self.btn_update)
        self.side = QFrame()
        self.side.setObjectName("sidebar")
        self.side.setFixedWidth(230)
        sl = QVBoxLayout(self.side)
        sl.setContentsMargins(14, 20, 14, 16)
        sl.setSpacing(4)
        sl.addWidget(brand)
        sl.addSpacing(18)
        sl.addWidget(self.nav, 1)
        sl.addWidget(data_box)
        sl.addSpacing(8)
        sl.addLayout(ver_row)

        central = QWidget()
        cl = QHBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(self.side)
        cl.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        # Nothing loaded yet: no sidebar, the load screen fills the window
        self.side.setVisible(False)
        self.pages[LOAD].header.title.setText(APP_NAME)
        self.go(LOAD)

        self.load_page.loaded.connect(self.on_loaded)
        self.events_page.event_activated.connect(self.show_event_on_chart)
        self.chart_page.open_thresholds.connect(self.edit_thresholds)

    def go(self, index: int) -> None:
        if index == LOAD:
            self.nav.setCurrentRow(-1)  # no item highlighted while on the load screen
            self.stack.setCurrentIndex(LOAD)
        else:
            self.nav.setCurrentRow(index - 1)

    def _nav_changed(self, row: int) -> None:
        if row >= 0:
            self.stack.setCurrentIndex(row + 1)

    @property
    def current_page(self) -> int:
        return self.stack.currentIndex()

    def data_pages_visible(self) -> bool:
        return not self.side.isHidden()

    def on_loaded(self, result: LoadResult) -> None:
        self.result = result
        self.events_page.set_events(result.events)
        self.data_page.set_store(result.store)
        self.chart_page.set_data(result.store, result.events)
        summary = LoadSummary.of(result.store, result.events)
        self.side_serial.setText(summary.serials or "–")
        self.side_range.setText(summary.range_text)
        self.side_status.setText(summary.side_status)
        self.pages[LOAD].header.title.setText("Nạp dữ liệu")
        self.side.setVisible(True)
        self.go(EVENTS)  # open the Events page right after loading

    def show_event_on_chart(self, ts) -> None:
        self.go(CHART)
        self.chart_page.show_event(ts)

    def edit_thresholds(self) -> None:
        log_params = self.result.store.columns_by_log_type() if self.result else {}
        if ThresholdDialog(log_params, self).exec():
            self.chart_page.reload_thresholds()
