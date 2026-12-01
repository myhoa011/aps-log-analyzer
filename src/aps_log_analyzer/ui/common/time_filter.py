"""Time range filter shared by the pages.

    Thời gian [Toàn bộ ▾]   Từ [10/08/2026 ▾] [00:00:00]   đến [11/08/2026 ▾] [13:46:10]

- The quick picker: whole range, one day with data, or custom ("Tùy chọn").
- Date and time are separate fields. Editing any field switches the quick picker to custom.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
from PySide6.QtCore import QDate, QTime, Signal
from PySide6.QtWidgets import QComboBox, QDateEdit, QHBoxLayout, QLineEdit, QTimeEdit, QWidget

from aps_log_analyzer.ui.common.widgets import filter_label

ALL_TIME, CUSTOM = "Toàn bộ", "Tùy chọn"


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
            # QSS padding does not move the text of a time edit (Qt ignores it), so set margins on the inner line edit
            w.findChild(QLineEdit).setTextMargins(9, 0, 0, 0)
            w.timeChanged.connect(self._edited)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(filter_label("Thời gian"))
        lay.addWidget(self.period)
        lay.addSpacing(8)
        lay.addWidget(filter_label("Từ"))
        lay.addWidget(self.from_date)
        lay.addWidget(self.from_time)
        lay.addSpacing(4)
        lay.addWidget(filter_label("đến"))
        lay.addWidget(self.to_date)
        lay.addWidget(self.to_time)

    # ---------- data ----------
    def set_extent(self, lo: pd.Timestamp | None, hi: pd.Timestamp | None) -> None:
        """Time range that has data. The days in the quick picker come from here."""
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
        """Back to the whole range."""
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
        """(from, to). 'to' includes the milliseconds of its last second."""
        lo = pd.Timestamp(datetime.combine(self.from_date.date().toPython(), self.from_time.time().toPython()))
        hi = pd.Timestamp(datetime.combine(self.to_date.date().toPython(), self.to_time.time().toPython()))
        return lo, hi + pd.Timedelta(milliseconds=999)

    @property
    def is_custom(self) -> bool:
        return self.period.currentText() == CUSTOM

    # ---------- events ----------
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
