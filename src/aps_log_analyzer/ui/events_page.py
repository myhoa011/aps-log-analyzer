"""Màn hình Sự kiện: danh sách lỗi, cảnh báo, đổi trạng thái theo thời gian, có bộ lọc.

Bộ lọc gồm 3 nhóm, đọc từ trái sang phải:
- Tìm + Thời gian (bộ lọc dùng chung, ngày và giờ là 2 ô riêng)
- Loại: nút bật/tắt có màu giống màu dòng trong bảng, kèm số sự kiện
- System: nút bật/tắt cho APS, APU 1…, kèm số sự kiện
Nút "Xóa bộ lọc" đưa mọi thứ về mặc định.
"""

from __future__ import annotations

import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTableView, QVBoxLayout, QWidget)

from aps_log_analyzer import events as E
from aps_log_analyzer.export import export_table
from aps_log_analyzer.io.reader import TIME_COL
from aps_log_analyzer.ui.export_ui import ExportError, ask_save_path, explain_error, range_tag, run_busy, show_saved
from aps_log_analyzer.ui.style import EVENT_COLORS
from aps_log_analyzer.ui.table_model import DataFrameModel
from aps_log_analyzer.ui.time_filter import TimeRangeFilter

HEADERS = {TIME_COL: "Thời điểm", "system": "System", "kind": "Loại", "action": "Diễn biến",
           "code": "Mã", "text": "Mô tả"}
KIND_COLOR = {E.ERROR: EVENT_COLORS["error"], E.WARNING: EVENT_COLORS["warning"], E.STATE: EVENT_COLORS["state"]}
KIND_KEY = {E.ERROR: "error", E.WARNING: "warning", E.STATE: "state"}


def _label(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("filterLabel")
    return lb


def _chip(text: str, kind: str = "") -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("chip")
    b.setCheckable(True)
    b.setChecked(True)
    b.setCursor(Qt.PointingHandCursor)
    if kind:
        b.setProperty("kind", kind)
    return b


def _divider() -> QFrame:
    d = QFrame()
    d.setFrameShape(QFrame.VLine)
    d.setObjectName("divider")
    return d


class EventsPage(QWidget):
    event_activated = Signal(object)  # pd.Timestamp, dùng ở giai đoạn 3 để nhảy biểu đồ

    def __init__(self, parent=None):
        super().__init__(parent)
        self.all: dict[str, pd.DataFrame] = {}
        self.system_boxes: dict[str, QPushButton] = {}
        self._busy = False  # chặn apply lặp khi đang đặt nhiều giá trị cùng lúc

        # --- hàng 1: thiết bị, tìm, thời gian, xóa bộ lọc ---
        self.device_label = _label("Thiết bị")
        self.device = QComboBox()
        self.device.setMinimumWidth(150)
        self.device.currentTextChanged.connect(self._device_changed)
        self.search = QLineEdit(placeholderText="Tìm theo mã hoặc mô tả")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(160)
        self.search.textChanged.connect(self.apply)
        self.time = TimeRangeFilter()
        self.time.changed.connect(self.apply)
        self.btn_reset = QPushButton("Xóa bộ lọc")
        self.btn_reset.setToolTip("Hiện lại toàn bộ sự kiện")
        self.btn_reset.clicked.connect(self.reset_filters)
        self.btn_export = QPushButton("Xuất file")
        self.btn_export.setToolTip("Lưu danh sách sự kiện đang hiện (theo bộ lọc) ra Excel hoặc CSV")
        self.btn_export.clicked.connect(self.export_file)
        self.only_changes = QCheckBox("Ẩn tình trạng đầu file")
        self.only_changes.setToolTip("Ẩn các mã đã có sẵn lúc file bắt đầu ghi (dòng 'Đang có' và 'Ban đầu'),\n"
                                     "chỉ giữ những gì xảy ra trong khoảng thời gian của file")
        self.only_changes.toggled.connect(self.apply)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.addWidget(self.device_label)
        row1.addWidget(self.device)
        row1.addWidget(self.search, 1)
        row1.addSpacing(8)
        row1.addWidget(self.only_changes)
        row1.addSpacing(8)
        row1.addWidget(self.btn_reset)
        row1.addWidget(self.btn_export)
        row_time = QHBoxLayout()
        row_time.addWidget(self.time)
        row_time.addStretch()

        # --- hàng 2: loại, system, tùy chọn ---
        self.kind_boxes = {k: _chip(k, KIND_KEY[k]) for k in (E.ERROR, E.WARNING, E.STATE)}
        for b in self.kind_boxes.values():
            b.toggled.connect(self.apply)
        self.sys_row = QHBoxLayout()
        self.sys_row.setSpacing(6)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        row2.addWidget(_label("Loại"))
        for b in self.kind_boxes.values():
            row2.addWidget(b)
        row2.addSpacing(10)
        row2.addWidget(_divider())
        row2.addSpacing(10)
        row2.addWidget(_label("System"))
        row2.addLayout(self.sys_row)
        row2.addStretch()

        panel = QFrame()
        panel.setObjectName("panel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(16, 12, 16, 12)
        pl.setSpacing(10)
        pl.addLayout(row1)
        pl.addLayout(row_time)
        pl.addLayout(row2)

        # --- bảng ---
        self.model = DataFrameModel(headers=HEADERS)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setSortingEnabled(True)
        self.view.setSelectionBehavior(QTableView.SelectRows)
        self.view.verticalHeader().setVisible(False)
        self.view.verticalHeader().setDefaultSectionSize(26)
        self.view.horizontalHeader().setStretchLastSection(True)
        self.view.doubleClicked.connect(self._activated)
        self.count = QLabel("")
        self.count.setObjectName("muted")
        hint = QLabel("Chữ xám: mã đã hết")
        hint.setObjectName("muted")
        info = QHBoxLayout()
        info.addWidget(self.count)
        info.addStretch()
        info.addWidget(hint)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(panel)
        lay.addLayout(info)
        lay.addWidget(self.view, 1)

    # ---------- dữ liệu ----------
    def set_events(self, events: dict[str, pd.DataFrame]) -> None:
        self.all = events
        self.device.blockSignals(True)
        self.device.clear()
        self.device.addItems(list(events))
        self.device.blockSignals(False)
        many = len(events) > 1  # chỉ hiện ô thiết bị khi có nhiều hơn 1 thiết bị
        self.device_label.setVisible(many)
        self.device.setVisible(many)
        self._device_changed(self.device.currentText())

    def _events(self) -> pd.DataFrame | None:
        return self.all.get(self.device.currentText())

    def _device_changed(self, serial: str) -> None:
        for b in self.system_boxes.values():
            self.sys_row.removeWidget(b)
            b.deleteLater()
        self.system_boxes = {}
        ev = self._events()
        has = ev is not None and len(ev)
        self.time.blockSignals(True)
        self.time.set_extent(ev[TIME_COL].min() if has else None, ev[TIME_COL].max() if has else None)
        self.time.blockSignals(False)
        if has:
            for s in sorted(ev["system"].unique(), key=lambda x: (x != "APS", x)):
                b = _chip(s)
                b.toggled.connect(self.apply)
                self.sys_row.addWidget(b)
                self.system_boxes[s] = b
        self.reset_filters()

    # ---------- lọc ----------
    def reset_filters(self) -> None:
        self._busy = True
        self.search.clear()
        for b in list(self.kind_boxes.values()) + list(self.system_boxes.values()):
            b.setChecked(True)
        self.only_changes.setChecked(False)
        self.time.blockSignals(True)
        self.time.reset()
        self.time.blockSignals(False)
        self._busy = False
        self.apply()

    def _base_mask(self, ev: pd.DataFrame) -> pd.Series:
        """Điều kiện chung (thời gian, tìm, tình trạng đầu file), chưa tính Loại và System."""
        lo, hi = self.time.bounds()
        m = ev[TIME_COL].between(lo, hi)
        if self.only_changes.isChecked():
            m &= ~ev["action"].isin([E.PRESENT, E.INITIAL])
        q = self.search.text().strip()
        if q:
            m &= ev["text"].str.contains(q, case=False, regex=False) | (ev["code"].astype(str) == q)
        return m

    def filtered(self) -> pd.DataFrame:
        ev = self._events()
        if ev is None:
            return pd.DataFrame(columns=list(HEADERS))
        systems = [s for s, b in self.system_boxes.items() if b.isChecked()]
        kinds = [k for k, b in self.kind_boxes.items() if b.isChecked()]
        m = self._base_mask(ev) & ev["system"].isin(systems) & ev["kind"].isin(kinds)
        return ev[m]

    def _update_counts(self, ev: pd.DataFrame) -> None:
        """Số trên mỗi nút = số sự kiện sẽ hiện nếu bật nút đó (theo các bộ lọc còn lại)."""
        base = self._base_mask(ev)
        systems = [s for s, b in self.system_boxes.items() if b.isChecked()]
        kinds = [k for k, b in self.kind_boxes.items() if b.isChecked()]
        by_kind = ev[base & ev["system"].isin(systems)]["kind"].value_counts()
        by_sys = ev[base & ev["kind"].isin(kinds)]["system"].value_counts()
        for k, b in self.kind_boxes.items():
            b.setText(f"{k}  {int(by_kind.get(k, 0)):,}")
        for s, b in self.system_boxes.items():
            b.setText(f"{s}  {int(by_sys.get(s, 0)):,}")

    def apply(self, *_) -> None:
        if self._busy:
            return
        ev = self._events()
        if ev is None or ev.empty:
            self.model.set_frame(pd.DataFrame(columns=list(HEADERS)))
            self.count.setText("Không có sự kiện")
            return
        df = self.filtered()
        bg = [KIND_COLOR.get(k) for k in df["kind"]]
        fg = [EVENT_COLORS["cleared_fg"] if a == E.CLEAR else None for a in df["action"]]
        self.model.set_frame(df, background=bg, foreground=fg)
        self.view.resizeColumnsToContents()
        self.view.horizontalHeader().setSectionResizeMode(len(HEADERS) - 1, QHeaderView.Stretch)
        self._update_counts(ev)
        self.count.setText(f"Hiện {len(df):,} / {len(ev):,} sự kiện")

    # ---------- xuất file ----------
    def export_payload(self) -> dict:
        df = self.model.frame
        serial = self.device.currentText()
        lo, hi = self.time.bounds()
        kinds = [k for k, b in self.kind_boxes.items() if b.isChecked()]
        systems = [s for s, b in self.system_boxes.items() if b.isChecked()]
        info = {"Thiết bị": serial,
                "Khoảng thời gian": f"{lo:%d/%m/%Y %H:%M:%S} → {hi:%d/%m/%Y %H:%M:%S}" if lo is not None else "",
                "Loại": ", ".join(kinds), "System": ", ".join(systems),
                "Tìm": self.search.text().strip() or "(không)",
                "Ẩn tình trạng đầu file": "Có" if self.only_changes.isChecked() else "Không",
                "Số sự kiện": f"{len(df):,}"}
        t = df[TIME_COL] if len(df) else None
        tag = range_tag(t.min(), t.max()) if t is not None else ""
        return {"df": df.copy(), "headers": HEADERS, "sheet": "Sự kiện", "info": info,
                "name": f"{serial}_SuKien_{tag}"}

    def export_file(self) -> None:
        if self.model.rowCount() == 0:
            QMessageBox.information(self, "Không có sự kiện", "Danh sách đang trống, không có gì để xuất.")
            return
        job = self.export_payload()
        path = ask_save_path(self, job["name"], ("xlsx", "csv"))
        if path is None:
            return
        try:
            run_busy(self, f"Đang lưu {len(job['df']):,} sự kiện…", export_table, job["df"], path,
                     job["headers"], job["sheet"], job["info"])
        except ExportError as e:
            explain_error(self, path, str(e))
            return
        show_saved(self, path, f"{len(job['df']):,} sự kiện")

    def _activated(self, index) -> None:
        ts = self.model.frame.iloc[index.row()][TIME_COL]
        self.event_activated.emit(pd.Timestamp(ts))
