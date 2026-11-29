"""Fixture cho test giao diện (Qt offscreen, không cần màn hình)."""

import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aps_log_analyzer.ui.common.workers import LoadResult  # noqa: E402
from aps_log_analyzer.ui.main_window import MainWindow  # noqa: E402

SAMPLES = str(Path(__file__).resolve().parents[2] / "samples")


@pytest.fixture(scope="session")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def loaded(app) -> MainWindow:
    """Cửa sổ nạp mẫu thật bằng nút 'Nạp dữ liệu' (luồng nền), dùng cho test luồng nạp."""
    win = MainWindow()
    win.load_page.set_folder(SAMPLES)
    win.load_page.btn_load.click()
    t0 = time.perf_counter()
    while win.result is None and time.perf_counter() - t0 < 60:
        app.processEvents()  # vòng lặp giao diện vẫn chạy trong lúc nạp
        time.sleep(0.01)
    assert win.result is not None, "Nạp dữ liệu quá 60 giây"
    return win


@pytest.fixture(scope="module")
def win(app, loaded_store, loaded_events) -> MainWindow:
    """Cửa sổ đã có dữ liệu mẫu (dùng lại dữ liệu nạp sẵn của cả lượt test, nhanh hơn nạp lại)."""
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    w.on_loaded(LoadResult(loaded_store, loaded_events))
    app.processEvents()
    return w
