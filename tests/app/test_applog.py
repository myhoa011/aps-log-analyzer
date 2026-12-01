"""The app's error log (SPEC R10)."""

import logging
import sys
import threading

from aps_log_analyzer.app import applog


def test_log_goes_to_localappdata(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(applog, "_handler", None)
    old_hook, old_thread_hook = sys.excepthook, threading.excepthook
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        path = applog.setup_logging()
        assert path == tmp_path / "APSLogAnalyzer" / "logs" / "app.log"
        try:
            raise ValueError("test error")
        except ValueError:
            sys.excepthook(*sys.exc_info())  # no QApplication, so it only logs and shows no dialog
        applog._handler.flush()
        text = path.read_text(encoding="utf-8")
        assert "Starting APS Log Analyzer" in text
        assert "ValueError: test error" in text
    finally:
        for h in list(root.handlers):
            if h not in before:
                root.removeHandler(h)
                h.close()
        sys.excepthook, threading.excepthook = old_hook, old_thread_hook
