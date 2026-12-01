"""Recognise log files by name and scan folders.

File names follow manual section 10.5: Serial_YYYYMMDD_hhmmss.csv, e.g. APS-000346_20260811_000000.csv.
hhmmss is the time the file was started, so one day can have several files.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

_NAME = re.compile(r"^(?P<serial>.+?)_(?P<date>\d{8})_(?P<time>\d{6})\.csv$", re.IGNORECASE)


@dataclass(frozen=True)
class LogFileInfo:
    path: Path
    serial: str | None
    day: date | None
    start: datetime | None

    @property
    def recognized(self) -> bool:
        return self.serial is not None


def parse_log_filename(path: str | Path) -> LogFileInfo:
    """Split serial, day and start time from a file name. Unrecognised names are still returned, with None fields."""
    p = Path(path)
    m = _NAME.match(p.name)
    if m:
        try:
            d = datetime.strptime(m.group("date"), "%Y%m%d").date()
            t = datetime.strptime(m.group("time"), "%H%M%S").time()
            return LogFileInfo(p, m.group("serial"), d, datetime.combine(d, t))
        except ValueError:
            pass  # e.g. day 20261399: treat as not recognised
    return LogFileInfo(p, None, None, None)


def scan_folder(root: str | Path) -> tuple[list[LogFileInfo], list[Path]]:
    """Scan a folder and its subfolders.

    Returns (recognised files, .csv files with unrecognised names). The first list is sorted by serial, then time.
    """
    found: list[LogFileInfo] = []
    unknown: list[Path] = []
    for p in Path(root).rglob("*"):
        if not p.is_file() or p.suffix.lower() != ".csv":
            continue
        info = parse_log_filename(p)
        (found.append(info) if info.recognized else unknown.append(p))
    found.sort(key=lambda i: (i.serial, i.start, str(i.path)))
    unknown.sort()
    return found, unknown


def devices(files: list[LogFileInfo]) -> dict[str, list[date]]:
    """Which days each serial has."""
    out: dict[str, set[date]] = {}
    for f in files:
        if f.recognized:
            out.setdefault(f.serial, set()).add(f.day)
    return {s: sorted(ds) for s, ds in sorted(out.items())}


def select(files: list[LogFileInfo], serial: str, first: date, last: date) -> list[LogFileInfo]:
    """Files of one device within the day range [first, last]."""
    return [f for f in files if f.serial == serial and first <= f.day <= last]


__all__ = ["LogFileInfo", "parse_log_filename", "scan_folder", "devices", "select"]
