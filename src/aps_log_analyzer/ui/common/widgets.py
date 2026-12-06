"""Shared UI pieces: page header, stat cards, empty states, progress bar."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from aps_log_analyzer.ui.theme.style import ASSETS, NAVY


class ProgressBar(QProgressBar):
    """Progress bar whose percentage is white over the filled part and navy over the empty part,
    so it stays readable at any value."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTextVisible(False)  # the style would draw it in one colour; paintEvent draws it instead

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().paintEvent(event)
        text = self.text()
        span = self.maximum() - self.minimum()
        if not text or span <= 0:
            return
        inner = self.rect().adjusted(1, 1, -1, -1)  # inside the 1 px border of the style sheet
        filled = int(inner.width() * (self.value() - self.minimum()) / span)
        painter = QPainter(self)
        for clip, color in ((QRect(inner.left(), inner.top(), filled, inner.height()), QColor("white")),
                            (QRect(inner.left() + filled, inner.top(), inner.width() - filled, inner.height()),
                             QColor(NAVY))):
            painter.setClipRect(clip)
            painter.setPen(color)
            painter.drawText(inner, Qt.AlignCenter, text)
        painter.end()


def icon(name: str) -> QIcon:
    return QIcon(str(ASSETS / f"{name}.svg"))


def filter_label(text: str) -> QLabel:
    """Small label in front of a filter field (device, Log Type, System…)."""
    lb = QLabel(text)
    lb.setObjectName("filterLabel")
    return lb


def chip(text: str, kind: str = "", checkable: bool = True, checked: bool = False) -> QPushButton:
    """Pill-shaped toggle button; kind = 'error' | 'warning' | 'state' colours it by event kind."""
    b = QPushButton(text)
    b.setObjectName("chip")
    b.setCheckable(checkable)
    b.setChecked(checked)
    b.setCursor(Qt.PointingHandCursor)
    if kind:
        b.setProperty("kind", kind)
    return b


def divider() -> QFrame:
    """Vertical line separating groups of buttons."""
    d = QFrame()
    d.setFrameShape(QFrame.VLine)
    d.setObjectName("divider")
    return d


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.title = t = QLabel(title)
        t.setObjectName("pageTitle")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 4)
        lay.setSpacing(2)
        lay.addWidget(t)
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("pageSubtitle")
        self.subtitle.setWordWrap(True)
        lay.addWidget(self.subtitle)


def make_card(label: str) -> tuple[QFrame, QLabel]:
    card = QFrame()
    card.setObjectName("card")
    value = QLabel("–")
    value.setObjectName("cardValue")
    cap = QLabel(label)
    cap.setObjectName("cardLabel")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 12, 16, 12)
    lay.setSpacing(2)
    lay.addWidget(value)
    lay.addWidget(cap)
    return card, value


class EmptyState(QFrame):
    """Centered panel shown when there is no data: icon, title, text, steps and a button."""

    def __init__(self, icon_name: str, title: str, text: str = "", steps: list[str] | None = None,
                 button: str | None = None, on_click: Callable[[], None] | None = None,
                 button2: str | None = None, on_click2: Callable[[], None] | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("emptyState")
        box = QVBoxLayout()
        box.setSpacing(10)
        box.setAlignment(Qt.AlignCenter)
        ic = QLabel()
        ic.setPixmap(icon(icon_name).pixmap(QSize(64, 64)))
        ic.setAlignment(Qt.AlignCenter)
        box.addWidget(ic)
        t = QLabel(title)
        t.setObjectName("emptyTitle")
        t.setAlignment(Qt.AlignCenter)
        box.addWidget(t)
        if text:
            d = QLabel(text)
            d.setObjectName("emptyText")
            d.setAlignment(Qt.AlignCenter)
            d.setWordWrap(True)
            d.setFixedWidth(460)
            box.addWidget(d, 0, Qt.AlignCenter)
        if steps:
            for i, s in enumerate(steps, 1):
                row = QHBoxLayout()
                num = QLabel(str(i))
                num.setObjectName("stepNum")
                num.setAlignment(Qt.AlignCenter)
                num.setFixedSize(24, 24)
                lb = QLabel(s)
                lb.setObjectName("emptyText")
                row.addWidget(num)
                row.addWidget(lb)
                row.addStretch()
                w = QWidget()
                w.setLayout(row)
                w.setFixedWidth(420)
                box.addWidget(w, 0, Qt.AlignCenter)
        if button:
            self.button = QPushButton(button)
            self.button.setObjectName("primary")
            if on_click:
                self.button.clicked.connect(on_click)
            btns = QHBoxLayout()
            btns.setSpacing(10)
            btns.addStretch()
            btns.addWidget(self.button)
            if button2:  # secondary button next to the primary one
                self.button2 = QPushButton(button2)
                if on_click2:
                    self.button2.clicked.connect(on_click2)
                btns.addWidget(self.button2)
            btns.addStretch()
            box.addSpacing(6)
            box.addLayout(btns)
        outer = QVBoxLayout(self)
        outer.addStretch(1)
        outer.addLayout(box)
        outer.addStretch(2)
