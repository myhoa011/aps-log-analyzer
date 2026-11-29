"""Bộ lọc thời gian dùng chung cho các trang.

    Thời gian [Toàn bộ ▾]   Từ [10/08/2026 ▾] [00:00:00]   đến [11/08/2026 ▾] [13:46:10]

- Ô "Thời gian" chọn nhanh: Toàn bộ, từng ngày có dữ liệu, hoặc Tùy chọn.
- Ngày và giờ là 2 ô riêng. Tự sửa một ô bất kỳ thì ô chọn nhanh chuyển sang "Tùy chọn".
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
from PySide6.QtCore import QDate, QTime, Signal
from PySide6.QtWidgets import QComboBox, QDateEdit, QHBoxLayout, QLabel, QLineEdit, QTimeEdit, QWidget

ALL_TIME, CUSTOM = "Toàn bộ", "Tùy chọn"


def _label(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("filterLabel")
    return lb


class TimeRangeFilter(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lo: pd.Timestamp | None = None
        self._hi: pd.Timestamp | None = None
        self.period = QComboBox()
        self.period.setMinimumWidth(100)
        self.period.setToolTip("Chọn nhanh khoảng thời gian, hoặc sửa ô ngày / giờ để chọn tùy ý")
        self.period.currentIndexChanged.connect(self._period_changed)
        self.from_date = QDateEdit(calendarPopup=True, displayFormat="dd/MM/yyyy")
        self.from_time = QTimeEdit(displayFormat="HH:mm:ss")
        self.to_date = QDateEdit(calendarPopup=True, displayFormat="dd/MM/yyyy")
        self.to_time = QTimeEdit(displayFormat="HH:mm:ss")
        for w in (self.from_date, self.to_date):
            w.dateChanged.connect(self._edited)
        for w in (self.from_time, self.to_time):
            w.setToolTip("Gõ giờ, hoặc đặt con trỏ vào giờ / phút / giây rồi bấm mũi tên")
            w.setMinimumWidth(96)
            # padding của QSS không đẩy được chữ trong ô giờ (Qt bỏ qua), nên đặt lề cho ô chữ bên trong
            w.findChild(QLineEdit).setTextMargins(9, 0, 0, 0)
            w.timeChanged.connect(self._edited)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(_label("Thời gian"))
        lay.addWidget(self.period)
        lay.addSpacing(8)
        lay.addWidget(_label("Từ"))
        lay.addWidget(self.from_date)
        lay.addWidget(self.from_time)
        lay.addSpacing(4)
        lay.addWidget(_label("đến"))
        lay.addWidget(self.to_date)
        lay.addWidget(self.to_time)

    # ---------- dữ liệu ----------
    def set_extent(self, lo: pd.Timestamp | None, hi: pd.Timestamp | None) -> None:
        """Khoảng thời gian có dữ liệu. Danh sách ngày trong ô chọn nhanh lấy từ đây."""
        self._lo = lo.floor("s") if lo is not None else None
        self._hi = hi.ceil("s") if hi is not None else None
        self.period.blockSignals(True)
        self.period.clear()
        self.period.addItem(ALL_TIME)
        if self._lo is not None:
            for d in pd.date_range(self._lo.normalize(), self._hi.normalize(), freq="D"):
                self.period.addItem(f"Ngày {d:%d/%m}", d)
            qlo, qhi = QDate(self._lo.year, self._lo.month, self._lo.day), \
                QDate(self._hi.year, self._hi.month, self._hi.day)
            for w in (self.from_date, self.to_date):
                w.setDateRange(qlo, qhi)
        self.period.addItem(CUSTOM)
        self.period.blockSignals(False)
        self.reset()

    def reset(self) -> None:
        """Về 'Toàn bộ'."""
        self.period.setCurrentIndex(0)
        self._period_changed(0)

    def set_range(self, lo: pd.Timestamp, hi: pd.Timestamp) -> None:
        widgets = (self.from_date, self.from_time, self.to_date, self.to_time)
        for w in widgets:
            w.blockSignals(True)
        self.from_date.setDate(QDate(lo.year, lo.month, lo.day))
        self.from_time.setTime(QTime(lo.hour, lo.minute, lo.second))
        self.to_date.setDate(QDate(hi.year, hi.month, hi.day))
        self.to_time.setTime(QTime(hi.hour, hi.minute, hi.second))
        for w in widgets:
            w.blockSignals(False)

    def bounds(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        """(từ, đến). 'đến' tính cả phần mili giây của giây cuối."""
        lo = pd.Timestamp(datetime.combine(self.from_date.date().toPython(), self.from_time.time().toPython()))
        hi = pd.Timestamp(datetime.combine(self.to_date.date().toPython(), self.to_time.time().toPython()))
        return lo, hi + pd.Timedelta(milliseconds=999)

    @property
    def is_custom(self) -> bool:
        return self.period.currentText() == CUSTOM

    # ---------- sự kiện ----------
    def _period_changed(self, index: int) -> None:
        if index < 0 or self._lo is None:
            return
        text = self.period.itemText(index)
        if text == ALL_TIME:
            self.set_range(self._lo, self._hi)
        elif text != CUSTOM:
            day = self.period.itemData(index)
            self.set_range(max(day, self._lo), min(day + pd.Timedelta(days=1, seconds=-1), self._hi))
        self.changed.emit()

    def _edited(self, *_) -> None:
        self.period.blockSignals(True)
        self.period.setCurrentIndex(self.period.count() - 1)
        self.period.blockSignals(False)
        self.changed.emit()
