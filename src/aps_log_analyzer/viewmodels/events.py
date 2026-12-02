"""Events screen logic: filtering, chip counts, export preparation. No Qt."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

import pandas as pd

from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.export.naming import range_tag
from aps_log_analyzer.viewmodels.export_job import ExportJob

HEADERS = {TIME_COL: "Thời điểm", "system": "System", "kind": "Loại", "action": "Diễn biến",
           "code": "Mã", "text": "Mô tả"}
KINDS = (E.ERROR, E.WARNING, E.STATE)  # order of the kind buttons


def empty_frame() -> pd.DataFrame:
    return pd.DataFrame(columns=list(HEADERS))


def systems_of(ev: pd.DataFrame | None) -> list[str]:
    """Systems that have events, APS first."""
    if ev is None or ev.empty:
        return []
    return sorted(ev["system"].unique(), key=lambda x: (x != "APS", x))


def extent(ev: pd.DataFrame | None) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    if ev is None or ev.empty:
        return None, None
    return ev[TIME_COL].min(), ev[TIME_COL].max()


@dataclass
class EventFilter:
    """Filter chosen on the screen. kinds / systems = None means no filtering on that field."""

    lo: pd.Timestamp | None = None
    hi: pd.Timestamp | None = None
    search: str = ""
    kinds: Collection[str] | None = None
    systems: Collection[str] | None = None
    hide_initial: bool = False  # hide 'Đang có' / 'Ban đầu' rows (state at file start)

    def base_mask(self, ev: pd.DataFrame) -> pd.Series:
        """Common conditions (time, search, initial state), not yet kinds and Systems."""
        m = pd.Series(True, index=ev.index)
        if self.lo is not None and self.hi is not None:
            m &= ev[TIME_COL].between(self.lo, self.hi)
        if self.hide_initial:
            m &= ~ev["action"].isin([E.PRESENT, E.INITIAL])
        q = self.search.strip()
        if q:
            m &= ev["text"].str.contains(q, case=False, regex=False) | (ev["code"].astype(str) == q)
        return m

    def _in(self, ev: pd.DataFrame, column: str, allowed: Collection[str] | None) -> pd.Series:
        return pd.Series(True, index=ev.index) if allowed is None else ev[column].isin(list(allowed))

    def apply(self, ev: pd.DataFrame | None) -> pd.DataFrame:
        if ev is None:
            return empty_frame()
        return ev[self.base_mask(ev) & self._in(ev, "kind", self.kinds) & self._in(ev, "system", self.systems)]

    def counts(self, ev: pd.DataFrame) -> tuple[dict[str, int], dict[str, int]]:
        """Number on each chip = events that would show if that chip were on (given the other filters).

        Returns (per kind, per System).
        """
        base = self.base_mask(ev)
        by_kind = ev[base & self._in(ev, "system", self.systems)]["kind"].value_counts()
        by_sys = ev[base & self._in(ev, "kind", self.kinds)]["system"].value_counts()
        return ({k: int(v) for k, v in by_kind.items()}, {s: int(v) for s, v in by_sys.items()})

    def describe(self) -> dict[str, str]:
        """The filter as text, written to the 'Thông tin' (information) sheet on export."""
        return {"Khoảng thời gian": f"{self.lo:%d/%m/%Y %H:%M:%S} → {self.hi:%d/%m/%Y %H:%M:%S}"
                if self.lo is not None and self.hi is not None else "",
                "Loại": ", ".join(self.kinds) if self.kinds is not None else "Tất cả",
                "System": ", ".join(self.systems) if self.systems is not None else "Tất cả",
                "Tìm": self.search.strip() or "(không)",
                "Ẩn tình trạng đầu file": "Có" if self.hide_initial else "Không"}


def count_text(shown: int, total: int) -> str:
    return "Không có sự kiện" if total == 0 else f"Hiện {shown:,} / {total:,} sự kiện"


def export_job(shown: pd.DataFrame, serial: str, flt: EventFilter) -> ExportJob:
    """Export exactly the list being shown (filters and sort order)."""
    info = {"Thiết bị": serial, **flt.describe(), "Số sự kiện": f"{len(shown):,}"}
    tag = range_tag(shown[TIME_COL].min(), shown[TIME_COL].max()) if len(shown) else ""
    return ExportJob(shown.copy(), HEADERS, "Sự kiện", f"{serial}_SuKien_{tag}", info, noun="sự kiện")
