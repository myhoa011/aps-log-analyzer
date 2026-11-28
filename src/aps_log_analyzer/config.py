"""Đường dẫn tới thư mục config, chạy được cả khi chạy từ mã nguồn lẫn khi đóng gói PyInstaller."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def config_dir() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller: config nằm cạnh file .exe
        return Path(sys.executable).resolve().parent / "config"
    return Path(__file__).resolve().parents[2] / "config"


def load_json(name: str) -> dict:
    return json.loads((config_dir() / name).read_text(encoding="utf-8"))


def param_name(header: str) -> str:
    """Tên thông số từ tên cột trong log: bỏ phần đơn vị sau dấu '/'. Ví dụ 'Riso34/kO' -> 'Riso34'."""
    return header.split("/", 1)[0].strip()
