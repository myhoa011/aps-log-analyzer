"""Events screen: errors, warnings and state changes over time, with filters.

The filter has 3 groups, read left to right:
- Search + time (shared time filter, date and time are separate fields)
- Kind: toggle buttons coloured like the table rows, with event counts
- System: toggle buttons for APS, APU 1…, with event counts
"Xóa bộ lọc" resets everything.

Filtering, counting and export preparation live in viewmodels/events.py; this file only builds widgets and wires signals.
"""

from __future__ import annotations

import pandas as pd
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPushButton, QTableView, QVBoxLayout, QWidget)

from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.ui.common.export_dialogs import run_export
from aps_log_analyzer.ui.common.table_model import DataFrameModel
from aps_log_analyzer.ui.common.time_filter import TimeRangeFilter
from aps_log_analyzer.ui.common.widgets import chip, divider, filter_label
from aps_log_analyzer.ui.theme.style import EVENT_COLORS
from aps_log_analyzer.viewmodels import events as vm
from aps_log_analyzer.viewmodels.events import HEADERS, EventFilter
from aps_log_analyzer.viewmodels.export_job import ExportJob

KIND_COLOR = {E.ERROR: EVENT_COLORS["error"], E.WARNING: EVENT_COLORS["warning"], E.STATE: EVENT_COLORS["state"]}
KIND_KEY = {E.ERROR: "error", E.WARNING: "warning", E.STATE: "state"}


class EventsPage(QWidget):
    event_activated = Signal(object)  # pd.Timestamp, used to jump to the chart

    def __init__(self, parent=None):
        super().__init__(parent)
        self.all: dict[str, pd.DataFrame] = {}
        self.system_boxes: dict[str, QPushButton] = {}
        self._busy = False  # block repeated apply() while setting several values at once

        # --- row 1: device, search, options, reset, export ---
        self.device_label = filter_label("Thiết bị")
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

        # --- row 2: kinds, systems ---
        self.kind_boxes = {k: chip(k, KIND_KEY[k], checked=True) for k in vm.KINDS}
        for b in self.kind_boxes.values():
            b.toggled.connect(self.apply)
        self.sys_row = QHBoxLayout()
        self.sys_row.setSpacing(6)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        row2.addWidget(filter_label("Loại"))
        for b in self.kind_boxes.values():
            row2.addWidget(b)
        row2.addSpacing(10)
        row2.addWidget(divider())
        row2.addSpacing(10)
        row2.addWidget(filter_label("System"))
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

        # --- table ---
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

    # ---------- data ----------
    def set_events(self, events: dict[str, pd.DataFrame]) -> None:
        self.all = events
        self.device.blockSignals(True)
        self.device.clear()
        self.device.addItems(list(events))
        self.device.blockSignals(False)
        many = len(events) > 1  # show the device picker only when there is more than one device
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
        self.time.blockSignals(True)
        self.time.set_extent(*vm.extent(ev))
        self.time.blockSignals(False)
        for s in vm.systems_of(ev):
            b = chip(s, checked=True)
            b.toggled.connect(self.apply)
            self.sys_row.addWidget(b)
            self.system_boxes[s] = b
        self.reset_filters()

    # ---------- filtering ----------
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

    def current_filter(self) -> EventFilter:
        """Read the filter from the screen fields."""
        lo, hi = self.time.bounds()
        return EventFilter(lo=lo, hi=hi, search=self.search.text(),
                           kinds=[k for k, b in self.kind_boxes.items() if b.isChecked()],
                           systems=[s for s, b in self.system_boxes.items() if b.isChecked()],
                           hide_initial=self.only_changes.isChecked())

    def filtered(self) -> pd.DataFrame:
        return self.current_filter().apply(self._events())

    def apply(self, *_) -> None:
        if self._busy:
            return
        ev = self._events()
        if ev is None or ev.empty:
            self.model.set_frame(vm.empty_frame())
            self.count.setText(vm.count_text(0, 0))
            return
        flt = self.current_filter()
        df = flt.apply(ev)
        bg = [KIND_COLOR.get(k) for k in df["kind"]]
        fg = [EVENT_COLORS["cleared_fg"] if a == E.CLEAR else None for a in df["action"]]
        self.model.set_frame(df, background=bg, foreground=fg)
        self.view.resizeColumnsToContents()
        self.view.horizontalHeader().setSectionResizeMode(len(HEADERS) - 1, QHeaderView.Stretch)
        by_kind, by_sys = flt.counts(ev)
        for k, b in self.kind_boxes.items():
            b.setText(f"{k}  {by_kind.get(k, 0):,}")
        for s, b in self.system_boxes.items():
            b.setText(f"{s}  {by_sys.get(s, 0):,}")
        self.count.setText(vm.count_text(len(df), len(ev)))

    # ---------- export ----------
    def export_job(self) -> ExportJob:
        return vm.export_job(self.model.frame, self.device.currentText(), self.current_filter())

    def export_file(self) -> None:
        run_export(self, self.export_job())

    def _activated(self, index) -> None:
        ts = self.model.frame.iloc[index.row()][TIME_COL]
        self.event_activated.emit(pd.Timestamp(ts))
