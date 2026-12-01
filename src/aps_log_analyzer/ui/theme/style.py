"""App-wide look: fonts, colours, buttons and tables. The single place to change the app's appearance."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

ASSETS = Path(__file__).resolve().parent / "assets"
CHEVRON = (ASSETS / "chevron-down.svg").as_posix()
CHEVRON_UP = (ASSETS / "chevron-up.svg").as_posix()

# Colours
NAVY = "#1F3864"
NAVY_HOVER = "#2B4C85"
ACCENT_BG = "#E8EEF8"
BORDER = "#D5DCE8"
TEXT = "#1F2633"
MUTED = "#6B7385"
WINDOW = "#F4F6FA"
SURFACE = "#FFFFFF"
ALT_ROW = "#F7F9FC"

# Event row colours (light backgrounds, readable when printed)
EVENT_COLORS = {
    "error": QColor("#FDECEC"),
    "warning": QColor("#FFF6E0"),
    "state": QColor("#EAF2FD"),
    "cleared_fg": QColor("#8A93A6"),
}

QSS = f"""
QWidget {{ color: {TEXT}; }}
QMainWindow, QTabWidget::pane {{ background: {WINDOW}; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 8px 18px; margin-right: 2px;
    border: none; border-bottom: 3px solid transparent; font-weight: 600;
}}
QTabBar::tab:selected {{ color: {NAVY}; border-bottom: 3px solid {NAVY}; }}
QTabBar::tab:hover:!selected {{ color: {TEXT}; }}
QTabBar::tab:disabled {{ color: #B8BECB; }}

QGroupBox {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px;
    margin-top: 14px; padding: 12px 10px 10px 10px; font-weight: 600;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {NAVY}; }}

QPushButton {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 14px;
}}
QPushButton:hover {{ border-color: {NAVY}; background: {ACCENT_BG}; }}
QPushButton:disabled {{ color: #A9B0BE; background: #F1F3F7; }}
QPushButton#primary {{ background: {NAVY}; color: white; border: none; font-weight: 600; padding: 8px 18px; }}
QPushButton#primary:hover {{ background: {NAVY_HOVER}; }}
QPushButton#primary:disabled {{ background: #9AA8C2; }}

QLineEdit, QComboBox, QDateEdit, QDateTimeEdit, QTimeEdit {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 4px 8px; min-height: 22px;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDateTimeEdit:focus, QTimeEdit:focus {{ border-color: {NAVY}; }}
QComboBox::drop-down, QDateEdit::drop-down, QDateTimeEdit::drop-down {{
    subcontrol-origin: padding; subcontrol-position: center right; width: 22px; border: none;
}}
QComboBox::down-arrow, QDateEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url("{CHEVRON}"); width: 12px; height: 12px;
}}
QTimeEdit {{ padding-right: 20px; }}
QTimeEdit::up-button, QTimeEdit::down-button {{
    subcontrol-origin: border; width: 18px; border: none; background: transparent;
}}
QTimeEdit::up-button {{ subcontrol-position: top right; margin-top: 3px; }}
QTimeEdit::down-button {{ subcontrol-position: bottom right; margin-bottom: 3px; }}
QTimeEdit::up-arrow {{ image: url("{CHEVRON_UP}"); width: 9px; height: 9px; }}
QTimeEdit::down-arrow {{ image: url("{CHEVRON}"); width: 9px; height: 9px; }}
QTimeEdit::up-button:hover, QTimeEdit::down-button:hover {{ background: {ACCENT_BG}; border-radius: 3px; }}

QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 4px; }}
QListWidget::item {{ padding: 6px 4px; border-radius: 4px; }}
QListWidget::item:selected {{ background: {ACCENT_BG}; color: {NAVY}; font-weight: 600; }}

QTableView {{
    background: {SURFACE}; alternate-background-color: {ALT_ROW}; border: 1px solid {BORDER};
    border-radius: 6px; gridline-color: #EDF0F5; selection-background-color: #CFDCF2; selection-color: {TEXT};
}}
QHeaderView::section {{
    background: {ACCENT_BG}; color: {NAVY}; font-weight: 600; padding: 6px 8px;
    border: none; border-right: 1px solid {BORDER}; border-bottom: 1px solid {BORDER};
}}
QTableCornerButton::section {{ background: {ACCENT_BG}; border: none; }}

QProgressBar {{ border: 1px solid {BORDER}; border-radius: 6px; background: {SURFACE}; height: 14px; text-align: center; }}
QProgressBar::chunk {{ background: {NAVY}; border-radius: 5px; }}

QStatusBar {{ background: {SURFACE}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#sectionTitle {{ color: {NAVY}; font-weight: 600; }}

QFrame#sidebar {{ background: {NAVY}; }}
QFrame#sidebar QLabel {{ color: white; }}
QLabel#brand {{ font-size: 15pt; font-weight: 700; }}
QFrame#sidebar QLabel#brandSub {{ color: #A9B8D6; font-size: 9pt; }}
QFrame#sideData {{ background: rgba(255,255,255,0.08); border-radius: 8px; }}
QFrame#sidebar QLabel#sideCap {{ color: #A9B8D6; font-size: 8pt; font-weight: 600; }}
QFrame#sidebar QLabel#sideSerial {{ font-size: 10.5pt; font-weight: 600; }}
QFrame#sidebar QLabel#sideMeta {{ color: #DCE4F3; font-size: 9pt; }}
QPushButton#sideLink {{
    background: transparent; border: none; color: #A9B8D6; font-size: 9pt; padding: 0; text-decoration: underline;
}}
QPushButton#sideLink:hover {{ color: white; }}
QPushButton#sideButton {{
    background: transparent; color: white; border: 1px solid rgba(255,255,255,0.35); border-radius: 6px;
    padding: 6px 10px;
}}
QPushButton#sideButton:hover {{ background: rgba(255,255,255,0.12); border-color: rgba(255,255,255,0.6); }}
QListWidget#nav {{ background: transparent; border: none; padding: 0; outline: 0; }}
QListWidget#nav::item {{ color: #C9D4EA; padding: 10px 10px; margin: 2px 0; border-radius: 6px; }}
QListWidget#nav::item:hover {{ background: rgba(255,255,255,0.08); color: white; }}
QListWidget#nav::item:selected {{ background: rgba(255,255,255,0.16); color: white; font-weight: 600; }}

QLabel#pageTitle {{ font-size: 18pt; font-weight: 700; color: {TEXT}; }}
QLabel#pageSubtitle {{ color: {MUTED}; }}
QFrame#panel {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#emptyState {{ background: {SURFACE}; border: 1px dashed #C3CCDD; border-radius: 12px; }}
QLabel#emptyTitle {{ font-size: 14pt; font-weight: 700; color: {TEXT}; }}
QLabel#emptyText {{ color: {MUTED}; }}
QLabel#stepNum {{ background: {ACCENT_BG}; color: {NAVY}; border-radius: 12px; font-weight: 700; }}

QLabel#filterLabel {{ color: {MUTED}; font-weight: 600; }}
QFrame#divider {{ color: {BORDER}; }}
QPushButton#chip {{
    background: {SURFACE}; color: {MUTED}; border: 1px solid {BORDER}; border-radius: 12px;
    padding: 3px 12px; min-height: 18px;
}}
QPushButton#chip:hover {{ border-color: {NAVY}; }}
QPushButton#chip:checked {{ background: {ACCENT_BG}; color: {NAVY}; border-color: #9FB2D6; }}
QPushButton#chip[kind="error"]:checked {{ background: #FDECEC; color: #9B2C2C; border-color: #EBB5B5; }}
QPushButton#chip[kind="warning"]:checked {{ background: #FFF6E0; color: #8A5A00; border-color: #EBCF8C; }}
QPushButton#chip[kind="state"]:checked {{ background: #EAF2FD; color: #1F4E8C; border-color: #A9C6EE; }}

QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#cardValue {{ color: {NAVY}; font-size: 16pt; font-weight: 700; }}
QLabel#cardLabel {{ color: {MUTED}; }}
QLabel#cardValueWarn {{ color: #B54708; font-size: 16pt; font-weight: 700; }}
"""


def apply_style(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor(WINDOW))
    pal.setColor(QPalette.Base, QColor(SURFACE))
    pal.setColor(QPalette.AlternateBase, QColor(ALT_ROW))
    pal.setColor(QPalette.Highlight, QColor("#CFDCF2"))
    pal.setColor(QPalette.HighlightedText, QColor(TEXT))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
