"""File and sheet names for exports."""

from __future__ import annotations

import re

_BAD_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")
_BAD_FILE_CHARS = re.compile(r'[<>:"/\\|?*]+')


def safe_filename(text: str) -> str:
    """Remove characters Windows does not allow in file names."""
    return _BAD_FILE_CHARS.sub("-", text).strip(" .-") or "export"


def sheet_title(text: str, part: int = 1) -> str:
    """Valid sheet name (max 31 characters); parts 2+ get ' (2)', ' (3)'…"""
    suffix = f" ({part})" if part > 1 else ""
    base = _BAD_SHEET_CHARS.sub("-", text).strip() or "Sheet"
    return base[: 31 - len(suffix)] + suffix


def range_tag(lo, hi) -> str:
    """Time part of a file name, e.g. 20260811-1327_20260811-1332."""
    if lo is None or hi is None:
        return ""
    return f"{lo:%Y%m%d-%H%M}_{hi:%Y%m%d-%H%M}"
