"""Load screen and sidebar "Đang xem" (currently viewing) box logic: display texts and the per-file report. No Qt."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from aps_log_analyzer.data.store import DataStore

REPORT_HEADERS = {"file": "File", "serial": "Thiết bị", "encoding": "Encoding", "data_lines": "Dòng dữ liệu",
                  "read": "Đọc được", "rejected": "Bị loại", "details": "Chi tiết"}
MAX_DAYS_LISTED = 31


def folder_text(folder: str | Path, n_files: int, n_devices: int, n_unknown: int) -> str:
    text = f"{folder}  —  {n_files} file log, {n_devices} thiết bị"
    if n_unknown:
        text += f" (bỏ qua {n_unknown} file tên sai mẫu)"
    return text


def days_text(days: list[date]) -> str:
    """'2 ngày: 10/08, 11/08' (2 days: …), listing at most 31 days."""
    shown = ", ".join(d.strftime("%d/%m") for d in days[:MAX_DAYS_LISTED])
    return f"{len(days)} ngày: {shown}{' …' if len(days) > MAX_DAYS_LISTED else ''}"


def report_frame(store: DataStore) -> pd.DataFrame:
    """'Chi tiết từng file' (per-file details) table: rows read, rows rejected and reasons."""
    rows = []
    for r in store.reports:
        p = r.parsed
        if p is None:
            rows.append((r.info.path.name, r.info.serial or "?", "", 0, 0, 0, f"Không đọc được: {r.error}"))
            continue
        details = [f"{n:,} dòng: {reason}" for reason, n in p.rejected_by_reason().items()] + p.warnings
        rows.append((r.info.path.name, r.info.serial or "(không rõ)", p.encoding, p.data_lines,
                     p.read_total, len(p.rejected), "; ".join(details)))
    return pd.DataFrame(rows, columns=list(REPORT_HEADERS))


@dataclass(frozen=True)
class LoadSummary:
    """Numbers and texts shown after loading."""

    files: int
    failed: int
    read: int
    rejected: int
    data_lines: int
    events: int
    serials: str
    lo: pd.Timestamp | None
    hi: pd.Timestamp | None

    @classmethod
    def of(cls, store: DataStore, events: dict[str, pd.DataFrame]) -> LoadSummary:
        lo, hi = store.time_extent()
        return cls(files=len(store.reports), failed=sum(r.parsed is None for r in store.reports),
                   read=store.read_total, rejected=store.rejected_total, data_lines=store.data_lines,
                   events=sum(len(e) for e in events.values()), serials=", ".join(store.serials()), lo=lo, hi=hi)

    @property
    def range_text(self) -> str:
        return f"{self.lo:%d/%m %H:%M} → {self.hi:%d/%m %H:%M}" if self.lo is not None else ""

    @property
    def status_text(self) -> str:
        msg = (f"Đã nạp {self.files} file: đọc được {self.read:,} dòng, bị loại {self.rejected:,} dòng"
               f" trên tổng {self.data_lines:,} dòng dữ liệu.")
        if self.failed:
            msg += f" {self.failed} file không đọc được (xem bảng)."
        return msg

    @property
    def cards(self) -> dict[str, str]:
        """Text of the 5 stat cards, by card key."""
        return {"device": self.serials or "–", "range": self.range_text or "–", "read": f"{self.read:,}",
                "rejected": f"{self.rejected:,}", "events": f"{self.events:,}"}

    @property
    def side_status(self) -> str:
        return f"{self.read:,} dòng · {self.events:,} sự kiện"
