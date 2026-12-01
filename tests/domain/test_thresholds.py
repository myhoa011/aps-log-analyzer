"""User-defined thresholds: shipped defaults, saving to the user folder, migration from 0.1.0 (SPEC R7)."""

import json
import sys

from aps_log_analyzer import config
from aps_log_analyzer.domain import thresholds as T
from aps_log_analyzer.domain.thresholds import load_thresholds


def test_default_thresholds(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    ths = load_thresholds()
    assert {(t.parameter, t.op, t.value) for t in ths} == {("VL1N", "<", 260), ("VL2N", "<", 260), ("VL3N", "<", 260)}


def test_save_goes_to_user_folder_and_keeps_note(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    shipped = (config.resources_dir() / "thresholds.json").read_bytes()
    items = [T.Threshold("Riso12", "<", 50, 60, "APS Stat 60s", "Người dùng")]
    T.save_thresholds(items)
    saved = tmp_path / "APSLogAnalyzer" / "thresholds.json"
    assert T.load_thresholds() == items
    assert "_note" in json.loads(saved.read_text(encoding="utf-8"))
    assert (config.resources_dir() / "thresholds.json").read_bytes() == shipped  # shipped defaults untouched


def test_user_file_overrides_shipped_resource(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    config.save_user_json("update.json", {"repo": "someone/fork"})
    assert config.load_json("update.json") == {"repo": "someone/fork"}
    assert "aps_error" in config.load_json("codes.json")  # no override: shipped file


def test_migrate_thresholds_from_0_1_0(tmp_path, monkeypatch):
    """0.1.0 kept config/thresholds.json next to the exe; an edited copy moves to the user folder once."""
    install = tmp_path / "install"
    (install / "config").mkdir(parents=True)
    (install / "config" / "thresholds.json").write_text('{"thresholds": [{"parameter": "Vdc", "op": ">", '
                                                         '"value": 1300}]}', encoding="utf-8")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lad"))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(install / "APSLogAnalyzer.exe"))
    assert [(t.parameter, t.value) for t in load_thresholds()] == [("Vdc", 1300)]
    assert (tmp_path / "lad" / "APSLogAnalyzer" / "thresholds.json").is_file()


def test_unedited_legacy_file_is_not_migrated(tmp_path, monkeypatch):
    install = tmp_path / "install"
    (install / "config").mkdir(parents=True)
    (install / "config" / "thresholds.json").write_bytes((config.resources_dir() / "thresholds.json").read_bytes())
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lad"))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(install / "APSLogAnalyzer.exe"))
    load_thresholds()
    assert not (tmp_path / "lad" / "APSLogAnalyzer" / "thresholds.json").exists()
