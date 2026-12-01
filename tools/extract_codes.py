"""Extract the error and warning code tables from the SINACON PV manual (PDF) into src/aps_log_analyzer/resources/codes.json.

Run once (or when a new edition of the manual is available):

    python tools/extract_codes.py "docs/sources/SINACON_PV_Operating_Instructions_2018_VI.pdf"

- Error and warning lists are extracted automatically from chapter 10 of the manual.
- The OpState tables are transcribed by hand from pages 157-159 (multi-line tables, hard to extract)
  and kept in this script so re-running keeps them.
- A developer must review the result against the PDF before use.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "aps_log_analyzer" / "resources" / "codes.json"

# Manual pages 158-159: state table of the inverter subunit (APU)
APU_OPSTATE = {
    "0": "Save energy",
    "30": "Booting",
    "50": "Off",
    "100": "Initializing DC connection",
    "130": "Waiting while DC connects",
    "160": "Precharging DC",
    "200": "DC connected",
    "300": "AC connection status",
    "330": "Initializing AC connection",
    "360": "Waiting while AC connects",
    "400": "Precharging AC",
    "500": "AC connected",
    "600": "AC connected, island grid",
    "3000": "MPPT mode active",
    "3010": "MPPT power limit",
    "3020": "MPPT current limit",
    "3030": "MPPT voltage limit",
    "3040": "MPPT cont. tracking up",
    "3050": "MPPT cont. tracking down",
    "3060": "MPPT cycl. active",
    "3070": "MPPT waiting Idc minimum",
    "10000": "Test mode",
}

# Manual page 157: state table of the inverter unit (APS). Value 20000 appears in logs
# but not in the manual, so it is left out and the app shows "chưa có mô tả" (no description).
APS_OPSTATE = {
    "0": "Save energy",
    "50": "Off",
    "200": "DC connection",
    "500": "AC connection",
    "3000": "MPPT mode active",
}

# Obvious typos in the manual
TYPO_FIXES = {"USB-dDevice full": "USB-device full"}

LINE = re.compile(r"^(\d{1,3}) (\S.*)$")


def pdf_lines(pdf_path: Path, first_page: int, last_page: int) -> list[str]:
    reader = PdfReader(str(pdf_path))
    lines: list[str] = []
    for i in range(first_page - 1, min(last_page, len(reader.pages))):
        try:
            text = reader.pages[i].extract_text() or ""
        except Exception:  # some pages are images without extractable text
            continue
        lines.extend(l.strip() for l in text.splitlines())
    return lines


def section(lines: list[str], start: str, end: str) -> list[str]:
    i = next(k for k, l in enumerate(lines) if l.startswith(start) and "...." not in l)
    j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith(end))
    return lines[i + 1 : j]


def parse_codes(lines: list[str]) -> dict[str, str]:
    codes: dict[str, str] = {}
    for line in lines:
        m = LINE.match(line)
        if not m:
            continue
        num, text = m.group(1), m.group(2).strip()
        text = TYPO_FIXES.get(text, text)
        if num in codes and codes[num] != text:
            raise ValueError(f"Code {num} appears twice with different text: {codes[num]!r} / {text!r}")
        codes[num] = text
    return dict(sorted(codes.items(), key=lambda kv: int(kv[0])))


def main(pdf_path: str) -> None:
    pdf = Path(pdf_path)
    # Chapter 10 spans roughly pages 255-300 of the 06/2018 manual
    lines = pdf_lines(pdf, 255, 300)
    aps_error = parse_codes(section(lines, "Các thông báo lỗi cho inverter unit hoàn chỉnh",
                                    "Các thông báo lỗi cho inverter subunit"))
    apu_error = parse_codes(section(lines, "Các thông báo lỗi cho inverter subunit",
                                    "10.2 Biện pháp khắc phục"))
    aps_warning = parse_codes(section(lines, "10.3 Các thông báo cảnh báo", "Warning number 1 —"))

    data = {
        "_source": "Siemens SINACON PV Operating Instructions 06/2018 (bản tiếng Việt): "
                   "OpState trang 157-159, lỗi trang 260-265, cảnh báo trang 290-292",
        "aps_opstate": APS_OPSTATE,
        "apu_opstate": APU_OPSTATE,
        "aps_error": aps_error,
        "apu_error": apu_error,
        "aps_warning": aps_warning,
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {len(aps_error)} APS errors, {len(apu_error)} APU errors, "
          f"{len(aps_warning)} APS warnings")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console defaults to cp1252
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
