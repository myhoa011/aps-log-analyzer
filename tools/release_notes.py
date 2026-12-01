"""Print the CHANGELOG.md section of a version (used as the GitHub release notes).

    python tools/release_notes.py 0.2.0 > release-notes.md

Exits with an error when the section is missing, so a release cannot go out without notes.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"


def section(text: str, version: str) -> str | None:
    """Body of '## [version] ...' up to the next '## [' heading, or None."""
    m = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else None


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit("usage: python tools/release_notes.py <version>")
    notes = section(CHANGELOG.read_text(encoding="utf-8"), sys.argv[1])
    if not notes:
        sys.exit(f"CHANGELOG.md has no section '## [{sys.argv[1]}]': add release notes before releasing")
    print(notes)


if __name__ == "__main__":
    main()
