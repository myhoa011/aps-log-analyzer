"""Auto-update UI: check for a new version in the background, ask the user, download with progress, restart."""

from __future__ import annotations

import logging
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog, QWidget

from aps_log_analyzer import __version__
from aps_log_analyzer.ui.common.export_dialogs import settings
from aps_log_analyzer.ui.common.widgets import ProgressBar
from aps_log_analyzer.update import install as I
from aps_log_analyzer.update.release import Release, UpdateConfig, check, plain_notes

log = logging.getLogger(__name__)
MAX_NOTES = 1200  # release-note characters shown in the dialog


class _CheckWorker(QObject):
    done = Signal(object)  # Release | None
    failed = Signal(str)

    def __init__(self, config: UpdateConfig):
        super().__init__()
        self.config = config

    def run(self) -> None:
        try:
            self.done.emit(check(self.config))
        except Exception as exc:  # noqa: BLE001 - no network, wrong repo… all just mean 'could not check'
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class _DownloadWorker(QObject):
    progress = Signal(int, int)
    done = Signal(object)  # Path: folder of the extracted new version
    failed = Signal(str)

    def __init__(self, rel: Release):
        super().__init__()
        self.rel = rel
        self.cancel = False

    def run(self) -> None:
        try:
            folder = I.staging_root() / self.rel.version
            zip_path = I.download(self.rel, folder, lambda d, t: self.progress.emit(d, t), lambda: self.cancel)
            self.done.emit(I.extract(zip_path, folder / "app"))
        except I.UpdateError as exc:
            self.failed.emit(str(exc))
        except Exception:  # noqa: BLE001
            log.error("Update download failed\n%s", traceback.format_exc())
            self.failed.emit("Không tải được bản cập nhật. Hãy kiểm tra kết nối Internet rồi thử lại.")


class UpdateController(QObject):
    """Attached to the main window; check(silent=True) at startup, check(silent=False) from the menu button.

    Worker signals are connected to methods of this object (which lives on the UI thread), never to lambdas:
    a lambda would run on the worker thread and dialogs must only be created on the UI thread.
    """

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.parent_widget = parent
        self.config = UpdateConfig.load()
        self._thread: QThread | None = None
        self._worker: QObject | None = None
        self._silent = True
        self._release: Release | None = None
        self._install_dir: Path | None = None
        self._progress: QProgressDialog | None = None

    # ---------- background thread ----------
    def _run(self, worker: QObject) -> None:
        self._thread = QThread(self)
        self._worker = worker
        worker.moveToThread(self._thread)
        self._thread.started.connect(worker.run)
        for sig in (worker.done, worker.failed):
            sig.connect(self._thread.quit)
        self._thread.start()

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    # ---------- check ----------
    def check(self, silent: bool) -> None:
        if self.busy:
            return
        if not self.config.enabled:
            if not silent:
                QMessageBox.information(self.parent_widget, "Cập nhật",
                                        "Chưa cài nơi lấy bản cập nhật.")
            return
        self._silent = silent
        worker = _CheckWorker(self.config)
        worker.done.connect(self._checked)
        worker.failed.connect(self._check_failed)
        self._run(worker)

    @Slot(str)
    def _check_failed(self, err: str) -> None:
        log.info("Update check failed: %s", err)
        if not self._silent:
            QMessageBox.warning(self.parent_widget, "Cập nhật",
                                "Không kiểm tra được bản cập nhật. Máy cần có Internet để kiểm tra.")

    @Slot(object)
    def _checked(self, rel: Release | None) -> None:
        if rel is None:
            log.info("Already on the latest version %s", __version__)
            if not self._silent:
                QMessageBox.information(self.parent_widget, "Cập nhật",
                                        f"Bạn đang dùng bản mới nhất ({__version__}).")
            return
        log.info("New version %s available (running %s)", rel.version, __version__)
        if self._silent and settings().value("skip_version", "") == rel.version:
            return
        self.offer(rel)

    # ---------- ask the user ----------
    def offer(self, rel: Release) -> None:
        install_dir = I.installed_dir()
        can_install = install_dir is not None and I.can_write(install_dir)
        box = QMessageBox(self.parent_widget)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle("Có bản cập nhật")
        box.setText(f"Đã có bản {rel.version} (bạn đang dùng {__version__}).")
        text = plain_notes(rel.notes)
        notes = text[:MAX_NOTES] + ("…" if len(text) > MAX_NOTES else "")
        if not can_install:
            notes += ("\n\nBản này không tự cập nhật được (chạy từ mã nguồn hoặc folder cài không cho ghi). "
                      "Hãy tải bản mới trên trang phát hành.")
        box.setInformativeText(notes or "Bấm Cập nhật ngay để tải và cài.")
        btn_now = box.addButton("Cập nhật ngay" if can_install else "Mở trang tải", QMessageBox.AcceptRole)
        box.addButton("Để sau", QMessageBox.RejectRole)
        btn_skip = box.addButton("Bỏ qua bản này", QMessageBox.DestructiveRole)
        box.setDefaultButton(btn_now)
        box.exec()
        if box.clickedButton() is btn_skip:
            settings().setValue("skip_version", rel.version)
        elif box.clickedButton() is btn_now:
            if can_install:
                self.download(rel, install_dir)
            else:
                QDesktopServices.openUrl(QUrl(rel.page_url))

    # ---------- download and install ----------
    def download(self, rel: Release, install_dir: Path) -> None:
        self._release, self._install_dir = rel, install_dir
        dlg = QProgressDialog(f"Đang tải bản {rel.version}…", "Hủy", 0, 100, self.parent_widget)
        dlg.setBar(ProgressBar())  # percentage readable on both the filled and the empty part
        dlg.setWindowTitle("Cập nhật")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)
        self._progress = dlg
        worker = _DownloadWorker(rel)
        dlg.canceled.connect(self._cancel_download)  # runs on the UI thread, only sets a flag
        worker.progress.connect(self._on_progress)
        worker.done.connect(self._ready)
        worker.failed.connect(self._download_failed)
        self._run(worker)

    @Slot()
    def _cancel_download(self) -> None:
        if isinstance(self._worker, _DownloadWorker):
            self._worker.cancel = True

    @Slot(int, int)
    def _on_progress(self, done: int, total: int) -> None:
        if total and self._progress is not None:
            self._progress.setValue(int(done * 100 / total))
            self._progress.setLabelText(f"Đang tải bản {self._release.version}: "
                                        f"{done / 1e6:.1f} / {total / 1e6:.1f} MB")

    def _close_progress(self) -> None:
        if self._progress is not None:
            self._progress.canceled.disconnect(self._cancel_download)
            self._progress.reset()
            self._progress.deleteLater()
            self._progress = None

    @Slot(str)
    def _download_failed(self, msg: str) -> None:
        self._close_progress()
        log.warning("Update failed: %s", msg)
        if "hủy" not in msg:
            QMessageBox.warning(self.parent_widget, "Cập nhật", msg)

    @Slot(object)
    def _ready(self, new_dir: Path) -> None:
        self._close_progress()
        rel, install_dir = self._release, self._install_dir
        QMessageBox.information(self.parent_widget, "Cập nhật",
                                f"Đã tải xong bản {rel.version}. App sẽ đóng và tự mở lại sau vài giây.")
        log.info("Installing version %s from %s into %s", rel.version, new_dir, install_dir)
        I.start_handover(new_dir, install_dir)
        QApplication.quit()
