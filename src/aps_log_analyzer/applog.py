"""Nhật ký lỗi của chính app (SPEC R10): %LOCALAPPDATA%\\APSLogAnalyzer\\logs\\app.log.

Ghi: lúc khởi động (phiên bản, máy), mỗi lần nạp (số file, số dòng, thời gian nạp), file đọc lỗi, lỗi khi xuất,
cảnh báo của Qt và mọi lỗi không bắt được. Giữ tối đa 5 file x 1 MB, file cũ tự xóa.
"""

from __future__ import annotations

import logging
import os
import platform
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from aps_log_analyzer import __version__

log = logging.getLogger("aps_log_analyzer")
_handler: logging.Handler | None = None


def log_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "APSLogAnalyzer" / "logs"


def log_file() -> Path:
    return log_dir() / "app.log"


def setup_logging() -> Path:
    """Bật ghi nhật ký ra file và bắt mọi lỗi chưa xử lý. Gọi một lần khi app khởi động."""
    global _handler
    path = log_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    if _handler is None:
        _handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
        _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        root.addHandler(_handler)
    sys.excepthook = _excepthook
    threading.excepthook = lambda a: _excepthook(a.exc_type, a.exc_value, a.exc_traceback)
    log.info("Khởi động APS Log Analyzer %s | Python %s | %s | đóng gói: %s", __version__,
             platform.python_version(), platform.platform(), bool(getattr(sys, "frozen", False)))
    return path


def install_qt_logging() -> None:
    """Chuyển cảnh báo của Qt (vd setGeometry) vào nhật ký thay vì in ra console."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    levels = {QtMsgType.QtDebugMsg: logging.DEBUG, QtMsgType.QtInfoMsg: logging.INFO,
              QtMsgType.QtWarningMsg: logging.WARNING, QtMsgType.QtCriticalMsg: logging.ERROR,
              QtMsgType.QtFatalMsg: logging.CRITICAL}
    qt_log = logging.getLogger("qt")
    qInstallMessageHandler(lambda mode, _ctx, msg: qt_log.log(levels.get(mode, logging.WARNING), msg))


def _excepthook(exc_type, exc, tb) -> None:
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc, tb)
        return
    log.critical("Lỗi không xử lý được", exc_info=(exc_type, exc, tb))
    try:  # báo cho người dùng, app vẫn chạy tiếp
        from PySide6.QtWidgets import QApplication, QMessageBox
        if QApplication.instance() is not None:
            QMessageBox.critical(None, "Có lỗi xảy ra",
                                 f"App gặp lỗi: {exc}\n\nChi tiết đã ghi vào:\n{log_file()}\n\n"
                                 "Bạn có thể tiếp tục dùng; nếu lỗi lặp lại, hãy gửi file này cho người hỗ trợ.")
    except Exception:  # noqa: BLE001 - đang xử lý lỗi, không để lỗi chồng lỗi
        pass
