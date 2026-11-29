"""Logic màn hình Bảng dữ liệu: chọn bảng, tiêu đề cột, lọc thời gian, chuẩn bị xuất. Không dùng Qt."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.params import ParamBook
from aps_log_analyzer.export.naming import range_tag
from aps_log_analyzer.viewmodels.export_job import ExportJob

DEFAULT_LOG_TYPE = "APU Stat 10s"  # bảng mở sẵn khi vừa nạp


def pick(options: list[str], *preferred: str) -> int:
    """Vị trí của lựa chọn ưu tiên đầu tiên có trong danh sách; 0 nếu không có (hoặc -1 nếu danh sách rỗng)."""
    for p in preferred:
        if p in options:
            return options.index(p)
    return 0 if options else -1


@dataclass
class TableSelection:
    """Bảng đang xem: thiết bị, Log Type, System và khoảng thời gian."""

    serial: str
    log_type: str
    system: str
    lo: pd.Timestamp | None = None
    hi: pd.Timestamp | None = None

    def table(self, store: DataStore | None) -> pd.DataFrame:
        if store is None or not self.system:
            return pd.DataFrame(columns=[TIME_COL])
        return store.table(self.serial, self.log_type, self.system)

    def rows(self, store: DataStore | None) -> tuple[pd.DataFrame, int]:
        """(các dòng trong khoảng thời gian, tổng số dòng của bảng)."""
        df = self.table(store)
        total = len(df)
        if total and self.lo is not None and self.hi is not None:
            df = df[df[TIME_COL].between(self.lo, self.hi)]
        return df, total


def headers(df: pd.DataFrame, params: ParamBook) -> tuple[dict[str, str], dict[str, str]]:
    """Tiêu đề cột có đơn vị (vd 'VL1N (V)') và chú thích khi rê chuột."""
    cols = [c for c in df.columns if c != TIME_COL]
    return ({TIME_COL: "Thời điểm", **{c: params.title(c) for c in cols}},
            {c: params.tooltip(c) for c in cols})


def count_text(shown: int, total: int) -> str:
    return f"{shown:,} dòng" if shown == total else f"{shown:,} / {total:,} dòng"


def export_job(shown: pd.DataFrame, sel: TableSelection, store: DataStore | None,
               head: dict[str, str]) -> ExportJob:
    """Bảng đang xem (đúng khoảng thời gian và thứ tự sắp xếp) cùng thông tin nguồn."""
    lo = shown[TIME_COL].min() if len(shown) else None
    hi = shown[TIME_COL].max() if len(shown) else None
    files = [r.info.path.name for r in store.reports if r.info.serial == sel.serial] if store else []
    info = {"Thiết bị": sel.serial, "Log Type": sel.log_type, "System": sel.system,
            "Khoảng thời gian": f"{lo:%d/%m/%Y %H:%M:%S} → {hi:%d/%m/%Y %H:%M:%S}" if lo is not None else "",
            "Số dòng": f"{len(shown):,}", "File nguồn": ", ".join(files)}
    name = f"{sel.serial}_{sel.log_type}_{sel.system}_{range_tag(lo, hi)}"
    return ExportJob(shown.copy(), dict(head), f"{sel.log_type} - {sel.system}", name, info)
