"""Điểm khởi chạy app: python -m aps_log_analyzer [folder log]"""

from __future__ import annotations

import sys


def main() -> None:
    from PySide6.QtWidgets import QApplication

    from aps_log_analyzer.ui.main_window import APP_NAME, MainWindow
    from aps_log_analyzer.ui.style import apply_style

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    apply_style(app)
    win = MainWindow()
    if len(sys.argv) > 1:  # mở sẵn một folder, tiện khi kiểm thử
        win.load_page.set_folder(sys.argv[1])
    win.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
