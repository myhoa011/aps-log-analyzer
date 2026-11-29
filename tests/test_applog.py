"""Test nhật ký lỗi của app (SPEC R10)."""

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
            raise ValueError("thử lỗi")
        except ValueError:
            sys.excepthook(*sys.exc_info())  # không có QApplication nên chỉ ghi log, không hiện hộp thoại
        applog._handler.flush()
        text = path.read_text(encoding="utf-8")
        assert "Khởi động APS Log Analyzer" in text
        assert "ValueError: thử lỗi" in text
    finally:
        for h in list(root.handlers):
            if h not in before:
                root.removeHandler(h)
                h.close()
        sys.excepthook, threading.excepthook = old_hook, old_thread_hook
