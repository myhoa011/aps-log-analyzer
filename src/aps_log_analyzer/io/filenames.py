"""Nhận diện file log theo tên và quét folder.

Tên file theo sách mục 10.5: SốSerial_YYYYMMDD_hhmmss.csv, ví dụ APS-000346_20260811_000000.csv.
hhmmss là giờ bắt đầu ghi file, nên một ngày có thể có nhiều file.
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
    """Tách serial, ngày, giờ bắt đầu từ tên file. Tên sai mẫu vẫn trả về, với các trường None."""
    p = Path(path)
    m = _NAME.match(p.name)
    if m:
        try:
            d = datetime.strptime(m.group("date"), "%Y%m%d").date()
            t = datetime.strptime(m.group("time"), "%H%M%S").time()
            return LogFileInfo(p, m.group("serial"), d, datetime.combine(d, t))
        except ValueError:
            pass  # ví dụ ngày 20261399: coi như không nhận ra
    return LogFileInfo(p, None, None, None)


def scan_folder(root: str | Path) -> tuple[list[LogFileInfo], list[Path]]:
    """Quét folder và các folder con.

    Trả về (file nhận ra được, file .csv có tên sai mẫu). Danh sách đầu sắp theo serial rồi thời điểm.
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
    """Mỗi serial có những ngày nào."""
    out: dict[str, set[date]] = {}
    for f in files:
        if f.recognized:
            out.setdefault(f.serial, set()).add(f.day)
    return {s: sorted(ds) for s, ds in sorted(out.items())}


def select(files: list[LogFileInfo], serial: str, first: date, last: date) -> list[LogFileInfo]:
    """Các file của một thiết bị trong khoảng ngày [first, last]."""
    return [f for f in files if f.serial == serial and first <= f.day <= last]


__all__ = ["LogFileInfo", "parse_log_filename", "scan_folder", "devices", "select"]
