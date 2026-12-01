"""Build the user guide PDF (guide/HUONG_DAN_SU_DUNG.pdf) from guide/HUONG_DAN_SU_DUNG.md.

    python tools/guide_screenshots.py   # refresh guide/img/ (needs the sample logs)
    python tools/build_guide.py

Markdown -> HTML (python-markdown) -> PDF (headless Chrome or Edge, both present on Windows).
The PDF is committed so the GitHub release build can ship it with the app.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "guide"
SOURCE = GUIDE / "HUONG_DAN_SU_DUNG.md"
PDF = GUIDE / "HUONG_DAN_SU_DUNG.pdf"
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: Arial, 'Segoe UI', sans-serif; font-size: 10.5pt; line-height: 1.5; color: #1a1a1a; }
h1 { font-size: 20pt; color: #1F3864; border-bottom: 2px solid #1F3864; padding-bottom: 6px; margin: 0 0 8px; }
h2 { font-size: 14pt; color: #1F3864; margin: 22px 0 8px; border-bottom: 1px solid #D9E1F2; padding-bottom: 3px;
     break-after: avoid; }
h3 { font-size: 12pt; color: #2F5496; margin: 16px 0 6px; break-after: avoid; }
p { margin: 6px 0; }
ul, ol { margin: 4px 0 8px; padding-left: 22px; }
li { margin: 2px 0; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 9.5pt; }
tr { break-inside: avoid; }
th { background: #1F3864; color: #fff; text-align: left; padding: 5px 7px; }
td { border: 1px solid #C9D3E6; padding: 4px 7px; vertical-align: top; }
tr:nth-child(even) td { background: #F4F7FC; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #F1F3F6; padding: 0 3px; border-radius: 3px; }
img { display: block; max-width: 82%; margin: 6px auto 4px; border: 1px solid #C9D3E6; border-radius: 4px;
      break-inside: avoid; }
"""


def to_html(text: str) -> str:
    import markdown

    # python-markdown needs a blank line before a list that follows a paragraph
    lines, out = text.split("\n"), []
    list_item = re.compile(r"^\s*([-*]|\d+\.)\s")
    for line in lines:
        if list_item.match(line) and out and out[-1].strip() and not list_item.match(out[-1]) \
                and not out[-1].startswith("|"):
            out.append("")
        out.append(line)
    body = markdown.markdown("\n".join(out), extensions=["tables", "fenced_code", "sane_lists"])
    return (f'<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>APS Log Analyzer - Hướng dẫn'
            f' sử dụng</title><style>{CSS}</style></head><body>{body}</body></html>')


def main() -> None:
    browser = next((b for b in BROWSERS if Path(b).is_file()), None)
    if browser is None:
        sys.exit("Chrome or Edge not found")
    html = GUIDE / ".guide.html"  # next to the images so relative img/ paths resolve
    html.write_text(to_html(SOURCE.read_text(encoding="utf-8")), encoding="utf-8")
    profile = tempfile.mkdtemp(prefix="aps_guide_browser_")
    try:
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={profile}", f"--print-to-pdf={PDF}", html.as_uri()],
                       check=True, capture_output=True, timeout=120)
    finally:
        html.unlink(missing_ok=True)
        shutil.rmtree(profile, ignore_errors=True)
    print(f"Wrote {PDF} ({PDF.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
