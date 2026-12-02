"""Update UI: the check and the download run in the background, but dialogs and the handover run on the UI thread."""

import hashlib
import shutil
import time

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QMessageBox, QWidget

from aps_log_analyzer.ui.common import update_dialogs as U
from aps_log_analyzer.update import install as I
from aps_log_analyzer.update.release import Release, UpdateConfig


def wait_until(app, cond, timeout=20):
    t0 = time.perf_counter()
    while not cond() and time.perf_counter() - t0 < timeout:
        app.processEvents()
        time.sleep(0.01)
    assert cond(), "timed out"


def fake_release(tmp_path) -> Release:
    app_dir = tmp_path / "build" / "APSLogAnalyzer"
    (app_dir / "_internal").mkdir(parents=True)
    (app_dir / I.EXE).write_text("exe 9.9.9")
    zip_path = shutil.make_archive(str(tmp_path / "APSLogAnalyzer-9.9.9-win64"), "zip", app_dir.parent, app_dir.name)
    data = open(zip_path, "rb").read()
    return Release("9.9.9", "v9.9.9", "notes", "APSLogAnalyzer-9.9.9-win64.zip", f"file:///{zip_path}",
                   len(data), hashlib.sha256(data).hexdigest(), "")


def test_check_offers_update_on_ui_thread(app, tmp_path, monkeypatch):
    rel = fake_release(tmp_path)
    monkeypatch.setattr(U, "check", lambda cfg: rel)
    seen = []
    monkeypatch.setattr(U.UpdateController, "offer",
                        lambda self, r: seen.append((r.version, QThread.currentThread() is app.thread())))
    ctl = U.UpdateController(QWidget())
    ctl.config = UpdateConfig("owner/repo")
    ctl.check(silent=True)
    wait_until(app, lambda: seen)
    assert seen == [("9.9.9", True)]


def test_check_failure_is_silent_at_startup(app, monkeypatch):
    def no_network(cfg):
        raise OSError("no network")
    monkeypatch.setattr(U, "check", no_network)
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a))
    ctl = U.UpdateController(QWidget())
    ctl.config = UpdateConfig("owner/repo")
    ctl.check(silent=True)
    wait_until(app, lambda: not ctl.busy)
    app.processEvents()
    assert shown == []


def test_download_then_handover_on_ui_thread(app, tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lad"))
    rel = fake_release(tmp_path)
    install_dir = tmp_path / "installed"
    install_dir.mkdir()
    handover, quits = [], []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(I, "start_handover",
                        lambda new_dir, dst: handover.append((new_dir, dst, QThread.currentThread() is app.thread())))
    monkeypatch.setattr(U.QApplication, "quit", lambda: quits.append(True))
    ctl = U.UpdateController(QWidget())
    ctl.download(rel, install_dir)
    wait_until(app, lambda: handover)
    new_dir, dst, on_ui_thread = handover[0]
    assert on_ui_thread and dst == install_dir and (new_dir / I.EXE).read_text() == "exe 9.9.9"
    assert quits == [True] and ctl._progress is None
