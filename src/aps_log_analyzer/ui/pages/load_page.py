"""Màn hình Nạp dữ liệu, đi theo từng bước: chọn folder → chọn thiết bị, ngày → nạp và xem báo cáo."""

from __future__ import annotations

import logging
import time
from datetime import date
from pathlib import Path

import pandas as pd
from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QDateEdit, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton,
                               QStackedWidget, QTableView, QVBoxLayout, QWidget)

from aps_log_analyzer.data.filenames import LogFileInfo, devices, parse_log_filename, scan_folder, select
from aps_log_analyzer.domain.codes import CodeBook
from aps_log_analyzer.ui.common.table_model import DataFrameModel
from aps_log_analyzer.ui.common.widgets import EmptyState, icon, make_card
from aps_log_analyzer.ui.common.workers import LoadResult, LoadWorker, start_in_thread

log = logging.getLogger(__name__)
FILES_TIP = "Dùng khi tên file không đúng mẫu SốSerial_YYYYMMDD_hhmmss.csv"
REPORT_HEADERS = {"file": "File", "serial": "Thiết bị", "encoding": "Encoding", "data_lines": "Dòng dữ liệu",
                  "read": "Đọc được", "rejected": "Bị loại", "details": "Chi tiết"}


def _qdate(d: date) -> QDate:
    return QDate(d.year, d.month, d.day)


def report_frame(result: LoadResult) -> pd.DataFrame:
    rows = []
    for r in result.store.reports:
        p = r.parsed
        if p is None:
            rows.append((r.info.path.name, r.info.serial or "?", "", 0, 0, 0, f"Không đọc được: {r.error}"))
            continue
        details = [f"{n:,} dòng: {reason}" for reason, n in p.rejected_by_reason().items()] + p.warnings
        rows.append((r.info.path.name, r.info.serial or "(không rõ)", p.encoding, p.data_lines,
                     p.read_total, len(p.rejected), "; ".join(details)))
    return pd.DataFrame(rows, columns=list(REPORT_HEADERS))


def data_range(result: LoadResult) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """Thời điểm đầu và cuối có dữ liệu, trên mọi bảng đã nạp."""
    tables = [r.parsed.tables for r in result.store.reports if r.parsed]
    lo = min((df["time"].iloc[0] for t in tables for df in t.values() if len(df)), default=None)
    hi = max((df["time"].iloc[-1] for t in tables for df in t.values() if len(df)), default=None)
    return lo, hi


class LoadPage(QWidget):
    loaded = Signal(object)  # LoadResult

    def __init__(self, book: CodeBook, parent=None):
        super().__init__(parent)
        self.book = book
        self.files: list[LogFileInfo] = []
        self.devs: dict[str, list[date]] = {}
        self._thread = None
        self._worker = None

        # --- chọn nguồn ---
        self.folder_label = QLabel("Chưa chọn folder")
        self.folder_label.setObjectName("muted")
        self.folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        btn_folder = QPushButton(icon("folder-dark"), "  Đổi folder")
        btn_folder.clicked.connect(self.choose_folder)
        btn_files = QPushButton("Mở file lẻ")
        btn_files.setToolTip(FILES_TIP)
        btn_files.clicked.connect(self.choose_files)
        src = QHBoxLayout()
        src.addWidget(self.folder_label, 1)
        src.addSpacing(8)
        src.addWidget(btn_folder)
        src.addWidget(btn_files)

        # --- thiết bị và ngày ---
        self.dev_list = QListWidget()
        self.dev_list.currentItemChanged.connect(self._device_changed)
        self.days_label = QLabel("")
        self.days_label.setObjectName("muted")
        self.days_label.setWordWrap(True)
        self.date_from = QDateEdit(calendarPopup=True, displayFormat="dd/MM/yyyy")
        self.date_to = QDateEdit(calendarPopup=True, displayFormat="dd/MM/yyyy")
        for w in (self.date_from, self.date_to):
            w.setEnabled(False)  # chưa có thiết bị thì chưa chọn ngày
            w.setSpecialValueText("—")  # hiện gạch ngang thay vì 01/01/2000 khi chưa có ngày
            w.setDate(w.minimumDate())
        self.btn_load = QPushButton("Nạp dữ liệu")
        self.btn_load.setObjectName("primary")
        self.btn_load.setEnabled(False)
        self.btn_load.clicked.connect(self.load_selected)
        form = QFormLayout()
        form.addRow("Từ ngày", self.date_from)
        form.addRow("Đến ngày", self.date_to)
        self.left_panel = left_panel = QFrame()
        left_panel.setObjectName("panel")
        left_panel.setFixedWidth(300)
        left = QVBoxLayout(left_panel)
        left.setContentsMargins(16, 14, 16, 16)
        title = QLabel("Thiết bị")
        title.setObjectName("sectionTitle")
        left.addWidget(title)
        left.addWidget(self.dev_list, 1)
        left.addWidget(self.days_label)
        left.addSpacing(4)
        left.addLayout(form)
        left.addSpacing(4)
        left.addWidget(self.btn_load)

        # --- tiến trình và báo cáo ---
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        self.cards = {}
        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        for key, label in (("device", "Thiết bị"), ("range", "Khoảng thời gian"), ("read", "Dòng đọc được"),
                           ("rejected", "Dòng bị loại"), ("events", "Sự kiện")):
            card, value = make_card(label)
            self.cards[key] = value
            cards_row.addWidget(card, {"device": 2, "range": 3}.get(key, 2))
        self.report_model = DataFrameModel(headers=REPORT_HEADERS)
        self.report_view = QTableView()
        self.report_view.setModel(self.report_model)
        self.report_view.horizontalHeader().setStretchLastSection(True)
        self.report_view.verticalHeader().setVisible(False)
        self.report_view.setAlternatingRowColors(True)
        report_title = QLabel("Chi tiết từng file")
        report_title.setObjectName("sectionTitle")
        results = QWidget()
        right = QVBoxLayout(results)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(10)
        right.addWidget(self.progress)
        right.addWidget(self.status)
        right.addWidget(report_title)
        right.addWidget(self.report_view, 1)

        # bước 2: đã chọn folder, chờ chọn thiết bị và ngày
        self.hint = EmptyState("empty-list", "Chọn thiết bị và khoảng ngày",
                               "Chọn ở khung bên trái, rồi bấm “Nạp dữ liệu”.")
        self.right_stack = QStackedWidget()
        self.right_stack.addWidget(self.hint)
        self.right_stack.addWidget(results)

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(left_panel)
        body.addWidget(self.right_stack, 1)
        self.cards_box = QWidget()
        self.cards_box.setLayout(cards_row)
        cards_row.setContentsMargins(0, 0, 0, 0)
        self.cards_box.setVisible(False)
        work = QWidget()
        wl = QVBoxLayout(work)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(12)
        wl.addLayout(src)
        wl.addWidget(self.cards_box)
        wl.addLayout(body, 1)

        # bước 1: mới mở app, chỉ có việc chọn nguồn log
        self.welcome = EmptyState(
            "empty-folder", "Chọn folder chứa file log",
            "App sẽ liệt kê các thiết bị và ngày có trong folder.",
            button="Chọn folder log", on_click=self.choose_folder,
            button2="Mở file lẻ", on_click2=self.choose_files)
        self.welcome.button2.setToolTip(FILES_TIP)

        self.stage = QStackedWidget()
        self.stage.addWidget(self.welcome)
        self.stage.addWidget(work)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stage)

    @property
    def started(self) -> bool:
        """Đã chọn nguồn log (qua bước chào)."""
        return self.stage.currentIndex() == 1

    # ---------- chọn nguồn ----------
    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Chọn folder chứa file log")
        if folder:
            self.set_folder(folder)

    def set_folder(self, folder: str | Path) -> None:
        self.files, unknown = scan_folder(folder)
        self.devs = devices(self.files)
        text = f"{folder}  —  {len(self.files)} file log, {len(self.devs)} thiết bị"
        if unknown:
            text += f" (bỏ qua {len(unknown)} file tên sai mẫu)"
        self.folder_label.setText(text)
        self.left_panel.setVisible(True)
        self.stage.setCurrentIndex(1)
        self.dev_list.clear()
        for serial, days in self.devs.items():
            item = QListWidgetItem(f"{serial}  ({len(days)} ngày)")
            item.setData(Qt.UserRole, serial)
            self.dev_list.addItem(item)
        if self.dev_list.count():
            self.dev_list.setCurrentRow(0)
        else:
            self.btn_load.setEnabled(False)
            self.days_label.setText("Không tìm thấy file log")

    def _device_changed(self, item: QListWidgetItem | None) -> None:
        if item is None:
            return
        days = self.devs[item.data(Qt.UserRole)]
        lo, hi = _qdate(days[0]), _qdate(days[-1])
        for w in (self.date_from, self.date_to):
            w.setEnabled(True)
            w.setSpecialValueText("")
            w.setDateRange(lo, hi)
        self.date_from.setDate(lo)
        self.date_to.setDate(hi)
        shown = ", ".join(d.strftime("%d/%m") for d in days[:31])
        self.days_label.setText(f"{len(days)} ngày: {shown}{' …' if len(days) > 31 else ''}")
        self.btn_load.setEnabled(True)

    def choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Chọn file log", "", "File CSV (*.csv)")
        if paths:
            self.folder_label.setText(f"{len(paths)} file chọn lẻ")
            self.left_panel.setVisible(False)  # file lẻ thì không cần chọn thiết bị, ngày
            self.stage.setCurrentIndex(1)
            self.start_load([parse_log_filename(p) for p in paths])

    # ---------- nạp ----------
    def load_selected(self) -> None:
        item = self.dev_list.currentItem()
        if item is None:
            return
        first, last = self.date_from.date().toPython(), self.date_to.date().toPython()
        if first > last:
            QMessageBox.warning(self, "Khoảng ngày", "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
            return
        chosen = select(self.files, item.data(Qt.UserRole), first, last)
        if not chosen:
            QMessageBox.information(self, "Không có dữ liệu", "Không có file nào trong khoảng ngày đã chọn.")
            return
        self.start_load(chosen)

    def start_load(self, files: list[LogFileInfo]) -> None:
        self.btn_load.setEnabled(False)
        self.right_stack.setCurrentIndex(1)
        self.progress.setRange(0, len(files))
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.status.setText("Đang nạp…")
        log.info("Bắt đầu nạp %d file: %s", len(files), ", ".join(f.path.name for f in files))
        self._t0 = time.perf_counter()
        self._worker = LoadWorker(files, self.book)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._thread = start_in_thread(self._worker, self)

    def _on_progress(self, i: int, n: int, name: str) -> None:
        self.progress.setValue(i)
        self.status.setText(f"Đang đọc {i}/{n}: {name}")

    def _on_finished(self, result: LoadResult) -> None:
        self.progress.setVisible(False)
        self.btn_load.setEnabled(self.dev_list.currentItem() is not None)
        s = result.store
        self.report_model.set_frame(report_frame(result))
        self.report_view.resizeColumnsToContents()
        self.report_view.horizontalHeader().setSectionResizeMode(len(REPORT_HEADERS) - 1, QHeaderView.Stretch)
        failed = sum(r.parsed is None for r in s.reports)
        log.info("Nạp xong %d file trong %.1f s: đọc %d dòng, loại %d / %d dòng, %d file lỗi",
                 len(s.reports), time.perf_counter() - self._t0, s.read_total, s.rejected_total,
                 s.data_lines, failed)
        for r in s.reports:
            if r.parsed is None:
                log.warning("Không đọc được %s: %s", r.info.path, r.error)
            elif r.parsed.rejected:
                log.warning("%s: loại %d dòng %s", r.info.path.name, len(r.parsed.rejected),
                            dict(r.parsed.rejected_by_reason()))
        msg = (f"Đã nạp {len(s.reports)} file: đọc được {s.read_total:,} dòng, bị loại {s.rejected_total:,} dòng"
               f" trên tổng {s.data_lines:,} dòng dữ liệu.")
        if failed:
            msg += f" {failed} file không đọc được (xem bảng)."
        self.status.setText(msg)
        self._fill_cards(result)
        self.cards_box.setVisible(True)
        self.loaded.emit(result)

    def _fill_cards(self, result: LoadResult) -> None:
        s = result.store
        lo, hi = data_range(result)
        self.cards["device"].setText(", ".join(s.serials()) or "–")
        self.cards["range"].setText(f"{lo:%d/%m %H:%M} → {hi:%d/%m %H:%M}" if lo is not None else "–")
        self.cards["read"].setText(f"{s.read_total:,}")
        self.cards["rejected"].setText(f"{s.rejected_total:,}")
        self.cards["rejected"].setObjectName("cardValueWarn" if s.rejected_total else "cardValue")
        self.cards["rejected"].style().unpolish(self.cards["rejected"])
        self.cards["rejected"].style().polish(self.cards["rejected"])
        self.cards["events"].setText(f"{sum(len(e) for e in result.events.values()):,}")

    def _on_failed(self, tb: str) -> None:
        log.error("Nạp dữ liệu bị lỗi\n%s", tb)
        self.progress.setVisible(False)
        self.btn_load.setEnabled(True)
        self.status.setText("Nạp dữ liệu bị lỗi.")
        QMessageBox.critical(self, "Lỗi khi nạp dữ liệu", tb[-2000:])
