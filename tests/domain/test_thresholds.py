"""User-defined thresholds: load and save (SPEC R7)."""

from aps_log_analyzer.domain import thresholds as T
from aps_log_analyzer.domain.thresholds import load_thresholds


def test_default_thresholds():
    ths = load_thresholds()
    assert {(t.parameter, t.op, t.value) for t in ths} == {("VL1N", "<", 260), ("VL2N", "<", 260), ("VL3N", "<", 260)}


def test_save_thresholds_roundtrip(tmp_path, monkeypatch):
    (tmp_path / "thresholds.json").write_text('{"_note": "giữ lại", "thresholds": []}', encoding="utf-8")
    monkeypatch.setattr("aps_log_analyzer.config.config_dir", lambda: tmp_path)
    items = [T.Threshold("Riso12", "<", 50, 60, "APS Stat 60s", "Người dùng")]
    T.save_thresholds(items)
    assert T.load_thresholds() == items
    assert "giữ lại" in (tmp_path / "thresholds.json").read_text(encoding="utf-8")
