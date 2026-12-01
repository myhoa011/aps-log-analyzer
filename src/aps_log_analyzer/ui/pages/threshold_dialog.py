"""Threshold dialog (SPEC R7): the user adds, edits and removes thresholds. The app never sets thresholds itself."""

from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTableWidget, QVBoxLayout)

from aps_log_analyzer.domain.thresholds import Threshold, load_thresholds, save_thresholds

COLUMNS = ["Log Type", "Thông số", "Điều kiện", "Giá trị", "Kéo dài tối thiểu (s)", "Nguồn của ngưỡng"]
ANY_LOG = "(mọi Log Type)"


class ThresholdDialog(QDialog):
    def __init__(self, log_params: dict[str, list[str]], parent=None):
        """log_params: Log Type -> parameter names present in the loaded data."""
        super().__init__(parent)
        self.setWindowTitle("Cài ngưỡng")
        self.resize(900, 420)
        self.log_params = log_params

        note = QLabel("Ngưỡng hiện thành đường nét đứt trên biểu đồ; các điểm vượt ngưỡng được đánh dấu đỏ.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(len(COLUMNS) - 1, QHeaderView.Stretch)
        for t in load_thresholds():
            self._add_row(t)

        btn_add = QPushButton("Thêm ngưỡng")
        btn_add.clicked.connect(lambda: self._add_row(None))
        btn_del = QPushButton("Xóa dòng đang chọn")
        btn_del.clicked.connect(self._delete_row)
        btn_save = QPushButton("Lưu")
        btn_save.setObjectName("primary")
        btn_save.clicked.connect(self._save)
        btn_cancel = QPushButton("Hủy")
        btn_cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        row.addStretch()
        row.addWidget(btn_cancel)
        row.addWidget(btn_save)
        lay = QVBoxLayout(self)
        lay.addWidget(note)
        lay.addWidget(self.table, 1)
        lay.addLayout(row)

    def _add_row(self, t: Threshold | None) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        log = QComboBox()
        log.addItems([ANY_LOG] + sorted(self.log_params))
        if t and t.log_type and log.findText(t.log_type) < 0:
            log.addItem(t.log_type)
        log.setCurrentText(t.log_type if t and t.log_type else (sorted(self.log_params) or [ANY_LOG])[0])
        param = QComboBox()
        param.setEditable(True)
        op = QComboBox()
        op.addItems(["<", ">"])
        value = QDoubleSpinBox(decimals=3, minimum=-1e9, maximum=1e9)
        dur = QDoubleSpinBox(decimals=1, minimum=0, maximum=86400)
        source = QLineEdit()

        def fill_params(log_type: str) -> None:
            cur = param.currentText()
            param.clear()
            names = self.log_params.get(log_type) or sorted({n for v in self.log_params.values() for n in v})
            param.addItems(names)
            if cur:
                param.setCurrentText(cur)

        log.currentTextChanged.connect(fill_params)
        fill_params(log.currentText())
        if t:
            param.setCurrentText(t.parameter)
            op.setCurrentText(t.op)
            value.setValue(t.value)
            dur.setValue(t.min_duration_s)
            source.setText(t.source)
        for c, w in enumerate((log, param, op, value, dur, source)):
            self.table.setCellWidget(r, c, w)
        self.table.resizeColumnsToContents()

    def _delete_row(self) -> None:
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)

    def thresholds(self) -> list[Threshold]:
        out = []
        for r in range(self.table.rowCount()):
            log, param, op, value, dur, source = (self.table.cellWidget(r, c) for c in range(len(COLUMNS)))
            name = param.currentText().strip()
            if not name:
                continue
            out.append(Threshold(parameter=name, op=op.currentText(), value=value.value(),
                                 min_duration_s=dur.value(),
                                 log_type=None if log.currentText() == ANY_LOG else log.currentText(),
                                 source=source.text().strip()))
        return out

    def _save(self) -> None:
        try:
            save_thresholds(self.thresholds())
        except OSError as exc:
            QMessageBox.critical(self, "Không lưu được", f"Không ghi được file ngưỡng:\n{exc}")
            return
        self.accept()
