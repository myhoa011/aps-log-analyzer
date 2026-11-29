"""Khởi động app: nhật ký, QApplication, theme, icon; mở cửa sổ chính hoặc chạy tự kiểm tra.

    python -m aps_log_analyzer                 mở app
    python -m aps_log_analyzer <folder log>    mở app, chọn sẵn folder (tiện khi kiểm thử)
    APSLogAnalyzer.exe --smoke <folder> [out]  tự kiểm tra bản đóng gói rồi thoát (xem smoke.py)
"""

from __future__ import annotations

import sys


def main() -> None:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from aps_log_analyzer.app.applog import install_qt_logging, setup_logging
    from aps_log_analyzer.ui.main_window import APP_NAME, MainWindow
    from aps_log_analyzer.ui.theme.style import ASSETS, apply_style

    setup_logging()
    install_qt_logging()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(ASSETS / "app.svg")))
    apply_style(app)
    args = sys.argv[1:]
    if args[:1] == ["--smoke"] and len(args) >= 2:
        from aps_log_analyzer.app import smoke
        sys.exit(smoke.run(app, args[1], args[2] if len(args) > 2 else None))
    win = MainWindow()
    if args:
        win.load_page.set_folder(args[0])
    win.show()
    sys.exit(app.exec())
