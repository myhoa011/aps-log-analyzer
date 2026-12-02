"""One table export request: data plus metadata, built on the UI thread, written in the background."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from aps_log_analyzer.export.tables import export_table


@dataclass
class ExportJob:
    df: pd.DataFrame
    headers: dict[str, str]
    sheet: str
    name: str  # suggested file name, without extension
    info: dict[str, str] = field(default_factory=dict)
    noun: str = "dòng"  # used in messages: "Đã lưu 1,234 dòng" (saved 1,234 rows)

    @property
    def rows(self) -> int:
        return len(self.df)

    def write(self, path):
        """Write .xlsx or .csv depending on the extension."""
        return export_table(self.df, path, self.headers, self.sheet, self.info)
