"""Run heavy work in a background thread so the UI stays responsive: loading data, writing files."""

from __future__ import annotations

import traceback
from typing import Callable

from PySide6.QtCore import QEventLoop, QObject, Qt, QThread, Signal
from PySide6.QtWidgets import QApplication, QProgressDialog, QWidget

from aps_log_analyzer.analysis.events import events_for_device
from aps_log_analyzer.data.filenames import LogFileInfo
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.codes import CodeBook


class LoadResult:
    def __init__(self, store: DataStore, events: dict):
        self.store = store
        self.events = events  # serial -> events DataFrame


class LoadWorker(QObject):
    progress = Signal(int, int, str)
    finished = Signal(object)  # LoadResult
    failed = Signal(str)

    def __init__(self, files: list[LogFileInfo], book: CodeBook):
        super().__init__()
        self.files = files
        self.book = book

    def run(self) -> None:
        try:
            store = DataStore()
            store.load(self.files, progress=lambda i, n, f: self.progress.emit(i, n, f.path.name))
            self.progress.emit(len(self.files), len(self.files), "Đang tạo danh sách sự kiện…")
            events = {s: events_for_device(store, s, self.book) for s in store.serials()}
            self.finished.emit(LoadResult(store, events))
        except Exception:
            self.failed.emit(traceback.format_exc())


def start_in_thread(worker: QObject, parent: QObject) -> QThread:
    thread = QThread(parent)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)
    thread.start()
    return thread


class FuncWorker(QObject):
    """Run any function in a background thread (used for exports)."""
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs

    def run(self) -> None:
        try:
            self.finished.emit(self.fn(*self.args, **self.kwargs))
        except Exception:
            self.failed.emit(traceback.format_exc())


class TaskError(Exception):
    """Error raised in a background task; the message is the traceback."""


def run_busy(parent: QWidget, text: str, fn: Callable, *args, **kwargs):
    """Run fn in a background thread and show a "saving…" dialog after 0.3 s. Errors in fn are re-raised here."""
    dlg = QProgressDialog(text, None, 0, 0, parent)
    dlg.setWindowTitle("Đang lưu")
    dlg.setWindowModality(Qt.WindowModal)
    dlg.setMinimumDuration(300)
    dlg.setCancelButton(None)
    out: dict = {}
    worker = FuncWorker(fn, *args, **kwargs)
    loop = QEventLoop()
    worker.finished.connect(lambda r: out.setdefault("result", r))
    worker.failed.connect(lambda tb: out.setdefault("error", tb))
    worker.finished.connect(loop.quit)
    worker.failed.connect(loop.quit)
    # Keep the worker and thread alive until the thread has fully stopped, then let Python clean up
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        thread.start()
        loop.exec()
    finally:
        thread.quit()
        thread.wait()
        QApplication.restoreOverrideCursor()
        dlg.close()
    if "error" in out:
        raise TaskError(out["error"])
    return out.get("result")


class ExportError(Exception):
    """Export error; the message is the traceback from the background thread."""
