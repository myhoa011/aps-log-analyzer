"""Where the app finds its files.

- Shipped resources (code tables, parameter units and groups, default thresholds, update source) live in the
  package: aps_log_analyzer/resources/ (in a PyInstaller build: _internal/aps_log_analyzer/resources/).
  An update replaces them.
- User data lives in %LOCALAPPDATA%\\APSLogAnalyzer\\ and an update never touches it: thresholds.json saved
  from the app, logs/, update/ (downloads). A resource file copied there (e.g. codes.json) overrides the
  shipped one, so tables can be edited without rebuilding.
- Version 0.1.0 kept config/ next to the .exe; edited thresholds found there are moved to the user folder.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

RESOURCES = Path(__file__).resolve().parent / "resources"


def resources_dir() -> Path:
    return RESOURCES


def user_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "APSLogAnalyzer"


def legacy_config_dir() -> Path | None:
    """config/ next to the .exe used by version 0.1.0; None when running from source."""
    if not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent / "config"


def migrate_legacy(name: str) -> None:
    """Copy a user-edited file from the old config/ folder to the user folder, once."""
    legacy = legacy_config_dir()
    target = user_dir() / name
    if legacy is None or target.exists() or not (legacy / name).is_file():
        return
    if (legacy / name).read_bytes() == (RESOURCES / name).read_bytes():
        return  # never edited: nothing to keep
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(legacy / name, target)


def load_json(name: str) -> dict:
    """User override from %LOCALAPPDATA%\\APSLogAnalyzer if present, otherwise the shipped resource."""
    user = user_dir() / name
    path = user if user.is_file() else RESOURCES / name
    return json.loads(path.read_text(encoding="utf-8"))


def save_user_json(name: str, data: dict) -> Path:
    path = user_dir() / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def param_name(header: str) -> str:
    """Parameter name from a log column header: drop the unit after '/'. E.g. 'Riso34/kO' -> 'Riso34'."""
    return header.split("/", 1)[0].strip()
