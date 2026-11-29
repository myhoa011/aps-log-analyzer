"""Nạp dữ liệu ở luồng nền để giao diện không bị treo."""

from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, QThread, Signal

from aps_log_analyzer.analysis.events import events_for_device
from aps_log_analyzer.data.filenames import LogFileInfo
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.codes import CodeBook


class LoadResult:
    def __init__(self, store: DataStore, events: dict):
        self.store = store
        self.events = events  # serial -> DataFrame sự kiện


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
    """Chạy một hàm bất kỳ ở luồng nền (dùng cho xuất file)."""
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
