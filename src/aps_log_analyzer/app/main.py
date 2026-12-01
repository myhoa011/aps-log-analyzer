"""App startup: logging, QApplication, theme, icon; open the main window or run a self-test.

    python -m aps_log_analyzer                 open the app
    python -m aps_log_analyzer <log folder>    open the app with a folder preselected (handy for testing)
    APSLogAnalyzer.exe --smoke <folder> [out]  self-test the packaged app and exit (see smoke.py)
    APSLogAnalyzer.exe --apply-update <install folder> <pid>
                                               called by the app itself while updating (see update/install.py)
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)


def apply_update(app, install_dir: str, pid: str) -> int:
    """Runs from the freshly downloaded version: wait for the old app to exit, copy over the install folder, restart."""
    from PySide6.QtWidgets import QMessageBox

    from aps_log_analyzer.update import install as I

    target = Path(install_dir)
    try:
        if not I.wait_for_exit(int(pid)):
            raise I.UpdateError("App cũ chưa đóng hẳn sau 60 giây.")
        I.apply_update(Path(sys.executable).resolve().parent, target)
        log.info("Updated %s", target)
        code = 0
    except Exception as exc:  # noqa: BLE001 - whatever fails, tell the user and keep the old version
        log.exception("Update failed")
        QMessageBox.critical(None, "Cập nhật không thành công",
                             f"{exc}\n\nApp vẫn giữ bản cũ. Chi tiết trong nhật ký của app.")
        code = 1
    if (target / I.EXE).is_file():
        I.launch(target / I.EXE)
    return code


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
    if args[:1] == ["--apply-update"] and len(args) >= 3:
        sys.exit(apply_update(app, args[1], args[2]))
    if args[:1] == ["--smoke"] and len(args) >= 2:
        from aps_log_analyzer.app import smoke
        sys.exit(smoke.run(app, args[1], args[2] if len(args) > 2 else None))
    win = MainWindow()
    if args:
        win.load_page.set_folder(args[0])
    win.show()
    if getattr(sys, "frozen", False):  # packaged build: remove installed update files, check for a newer version
        from PySide6.QtCore import QTimer

        from aps_log_analyzer.update.install import cleanup_staging
        cleanup_staging()
        if win.updates.config.check_on_start:
            QTimer.singleShot(2500, lambda: win.updates.check(silent=True))
    sys.exit(app.exec())
