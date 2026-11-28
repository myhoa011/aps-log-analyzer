"""Màn hình Bảng dữ liệu: dữ liệu gốc theo Log Type và System, lọc theo thời gian, sắp xếp được.

Khoảng thời gian được giữ nguyên khi đổi Log Type / System, để so cùng một đoạn giữa các bảng.
"""

from __future__ import annotations

import pandas as pd
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QTableView, QVBoxLayout, QWidget

from aps_log_analyzer.io.reader import TIME_COL
from aps_log_analyzer.model.store import DataStore
from aps_log_analyzer.params import ParamBook
from aps_log_analyzer.ui.table_model import DataFrameModel
from aps_log_analyzer.ui.time_filter import TimeRangeFilter


def _label(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("filterLabel")
    return lb


class DataPage(QWidget):
    def __init__(self, params: ParamBook, parent=None):
        super().__init__(parent)
        self.params = params
        self.store: DataStore | None = None
        self._headers: dict[str, str] = {}
        self._tips: dict[str, str] = {}

        self.device_label = _label("Thiết bị")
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

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.addWidget(self.device_label)
        row1.addWidget(self.device)
        row1.addWidget(_label("Log Type"))
        row1.addWidget(self.log_type)
        row1.addWidget(_label("System"))
        row1.addWidget(self.system)
        row1.addStretch()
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
        # Khoảng thời gian của cả thiết bị (mọi bảng), để giữ nguyên khi đổi bảng
        lo = hi = None
        if self.store:
            for lt in self.store.log_types(serial):
                for sy in self.store.systems(serial, lt):
                    t = self.store.table(serial, lt, sy)[TIME_COL]
                    if len(t):
                        lo = t.iloc[0] if lo is None else min(lo, t.iloc[0])
                        hi = t.iloc[-1] if hi is None else max(hi, t.iloc[-1])
        self.time.blockSignals(True)
        self.time.set_extent(lo, hi)
        self.time.blockSignals(False)
        self._fill_log_types(serial)

    def _fill_log_types(self, serial: str) -> None:
        self.log_type.blockSignals(True)
        self.log_type.clear()
        if self.store:
            self.log_type.addItems(self.store.log_types(serial))
            i = self.log_type.findText("APU Stat 10s")
            if i >= 0:
                self.log_type.setCurrentIndex(i)
        self.log_type.blockSignals(False)
        self._fill_systems(self.log_type.currentText())

    def _fill_systems(self, log_type: str) -> None:
        current = self.system.currentText()
        self.system.blockSignals(True)
        self.system.clear()
        if self.store:
            self.system.addItems(self.store.systems(self.device.currentText(), log_type))
            i = self.system.findText(current)  # giữ System đang chọn nếu bảng mới cũng có
            if i >= 0:
                self.system.setCurrentIndex(i)
        self.system.blockSignals(False)
        self._table_changed()

    def current_table(self) -> pd.DataFrame:
        if not self.store or not self.system.currentText():
            return pd.DataFrame(columns=[TIME_COL])
        return self.store.table(self.device.currentText(), self.log_type.currentText(), self.system.currentText())

    def _table_changed(self, *_) -> None:
        df = self.current_table()
        cols = [c for c in df.columns if c != TIME_COL]
        self._headers = {TIME_COL: "Thời điểm", **{c: self.params.title(c) for c in cols}}
        self._tips = {c: self.params.tooltip(c) for c in cols}
        self.apply()

    def apply(self, *_) -> None:
        df = self.current_table()
        total = len(df)
        if total:
            lo, hi = self.time.bounds()
            df = df[df[TIME_COL].between(lo, hi)]
        self.model.set_frame(df, headers=self._headers, tooltips=self._tips)
        self.view.resizeColumnsToContents()
        self.count.setText(f"{len(df):,} dòng" if len(df) == total else f"{len(df):,} / {total:,} dòng")
