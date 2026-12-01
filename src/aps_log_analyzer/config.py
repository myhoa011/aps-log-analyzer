"""Path to the config folder, both when running from source and from a PyInstaller build."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def config_dir() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller: config sits next to the .exe
        return Path(sys.executable).resolve().parent / "config"
    return Path(__file__).resolve().parents[2] / "config"


def load_json(name: str) -> dict:
    return json.loads((config_dir() / name).read_text(encoding="utf-8"))


def param_name(header: str) -> str:
    """Parameter name from a log column header: drop the unit after '/'. E.g. 'Riso34/kO' -> 'Riso34'."""
    return header.split("/", 1)[0].strip()
