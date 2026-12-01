"""Data table screen: raw data by Log Type and System, filtered by time, sortable.

The time range is kept when switching Log Type / System, to compare the same period across tables.
Table choice, column titles, filtering and export live in viewmodels/data_table.py.
"""

from __future__ import annotations

import pandas as pd
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QTableView,
                               QVBoxLayout, QWidget)

from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.params import ParamBook
from aps_log_analyzer.ui.common.export_dialogs import run_export
from aps_log_analyzer.ui.common.table_model import DataFrameModel
from aps_log_analyzer.ui.common.time_filter import TimeRangeFilter
from aps_log_analyzer.ui.common.widgets import filter_label
from aps_log_analyzer.viewmodels import data_table as vm
from aps_log_analyzer.viewmodels.data_table import TableSelection
from aps_log_analyzer.viewmodels.export_job import ExportJob


class DataPage(QWidget):
    def __init__(self, params: ParamBook, parent=None):
        super().__init__(parent)
        self.params = params
        self.store: DataStore | None = None
        self._headers: dict[str, str] = {}
        self._tips: dict[str, str] = {}

        self.device_label = filter_label("Thiết bị")
        self.device = QComboBox()
        self.device.setMinimumWidth(150)
        self.log_type = QComboBox()
        self.log_type.setMinimumWidth(190)
        self.system = QComboBox()
        self.system.setMinimumWidth(110)
        self.device.currentTextChanged.connect(self._device_changed)
        self.log_type.currentTextChanged.connect(self._fill_systems)
        self.system.currentTextChanged.connect(self._table_changed)
        self.time = TimeRangeFilter()
        self.time.changed.connect(self.apply)
        self.btn_reset = QPushButton("Xóa bộ lọc")
        self.btn_reset.setToolTip("Hiện toàn bộ thời gian")
        self.btn_reset.clicked.connect(self.time.reset)
        self.btn_export = QPushButton("Xuất file")
        self.btn_export.setToolTip("Lưu bảng đang xem (đúng khoảng thời gian và thứ tự sắp xếp) ra Excel hoặc CSV")
        self.btn_export.clicked.connect(self.export_file)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.addWidget(self.device_label)
        row1.addWidget(self.device)
        row1.addWidget(filter_label("Log Type"))
        row1.addWidget(self.log_type)
        row1.addWidget(filter_label("System"))
        row1.addWidget(self.system)
        row1.addStretch()
        row1.addWidget(self.btn_export)
        row2 = QHBoxLayout()
        row2.addWidget(self.time)
        row2.addStretch()
        row2.addWidget(self.btn_reset)
        panel = QFrame()
        panel.setObjectName("panel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(16, 12, 16, 12)
        pl.setSpacing(10)
        pl.addLayout(row1)
        pl.addLayout(row2)

        self.model = DataFrameModel()
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setSortingEnabled(True)
        self.view.setAlternatingRowColors(True)
        self.view.verticalHeader().setDefaultSectionSize(26)
        self.count = QLabel("")
        self.count.setObjectName("muted")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(panel)
        lay.addWidget(self.count)
        lay.addWidget(self.view, 1)

    def set_store(self, store: DataStore) -> None:
        self.store = store
        self.device.blockSignals(True)
        self.device.clear()
        self.device.addItems(store.serials())
        self.device.blockSignals(False)
        many = len(store.serials()) > 1
        self.device_label.setVisible(many)
        self.device.setVisible(many)
        self._device_changed(self.device.currentText())

    def _device_changed(self, serial: str) -> None:
        # Time range of the whole device (all tables), kept when switching tables
        lo, hi = self.store.time_extent(serial) if self.store else (None, None)
        self.time.blockSignals(True)
        self.time.set_extent(lo, hi)
        self.time.blockSignals(False)
        self._fill_log_types(serial)

    def _fill_log_types(self, serial: str) -> None:
        self.log_type.blockSignals(True)
        self.log_type.clear()
        if self.store:
            types = self.store.log_types(serial)
            self.log_type.addItems(types)
            self.log_type.setCurrentIndex(vm.pick(types, vm.DEFAULT_LOG_TYPE))
        self.log_type.blockSignals(False)
        self._fill_systems(self.log_type.currentText())

    def _fill_systems(self, log_type: str) -> None:
        current = self.system.currentText()
        self.system.blockSignals(True)
        self.system.clear()
        if self.store:
            systems = self.store.systems(self.device.currentText(), log_type)
            self.system.addItems(systems)
            self.system.setCurrentIndex(vm.pick(systems, current))  # keep the selected System if the new table has it
        self.system.blockSignals(False)
        self._table_changed()

    def selection(self) -> TableSelection:
        lo, hi = self.time.bounds()
        return TableSelection(self.device.currentText(), self.log_type.currentText(), self.system.currentText(),
                              lo, hi)

    def current_table(self) -> pd.DataFrame:
        return self.selection().table(self.store)

    def _table_changed(self, *_) -> None:
        self._headers, self._tips = vm.headers(self.current_table(), self.params)
        self.apply()

    def apply(self, *_) -> None:
        df, total = self.selection().rows(self.store)
        self.model.set_frame(df, headers=self._headers, tooltips=self._tips)
        self.view.resizeColumnsToContents()
        self.count.setText(vm.count_text(len(df), total))

    # ---------- export ----------
    def export_job(self) -> ExportJob:
        return vm.export_job(self.model.frame, self.selection(), self.store, self._headers)

    def export_file(self) -> None:
        run_export(self, self.export_job())
