"""CHANGELOG.md: every version has release notes, and the notes read well in the update dialog."""

import importlib.util
from pathlib import Path

from aps_log_analyzer import __version__
from aps_log_analyzer.update.release import plain_notes

ROOT = Path(__file__).resolve().parents[1]


def release_notes_module():
    spec = importlib.util.spec_from_file_location("release_notes", ROOT / "tools" / "release_notes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_current_version_has_notes():
    """The release workflow refuses to publish a version without a CHANGELOG.md section."""
    notes = release_notes_module().section((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), __version__)
    assert notes, f"add a '## [{__version__}]' section to CHANGELOG.md"


def test_section_stops_at_next_version():
    text = "# Log\n\n## [0.3.0] - 2026-12-10\n### Thêm\n- A\n\n## [0.2.0] - 2026-12-01\n- B\n"
    mod = release_notes_module()
    assert mod.section(text, "0.3.0") == "### Thêm\n- A"
    assert mod.section(text, "0.2.0") == "- B"
    assert mod.section(text, "0.1.0") is None


def test_plain_notes_for_the_dialog():
    md = "### Thêm\n- Bấm **Cập nhật ngay** để cài.\n  Nằm ở `%LOCALAPPDATA%`.\n\n### Sửa lỗi\n- Nút System"
    assert plain_notes(md) == "Thêm\n• Bấm Cập nhật ngay để cài.\n  Nằm ở %LOCALAPPDATA%.\n\nSửa lỗi\n• Nút System"
