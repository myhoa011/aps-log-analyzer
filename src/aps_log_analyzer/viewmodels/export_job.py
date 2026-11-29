"""Một yêu cầu xuất bảng: dữ liệu và thông tin kèm theo, dựng ở luồng giao diện, ghi file ở luồng nền."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from aps_log_analyzer.export.tables import export_table


@dataclass
class ExportJob:
    df: pd.DataFrame
    headers: dict[str, str]
    sheet: str
    name: str  # tên file gợi ý, chưa có đuôi
    info: dict[str, str] = field(default_factory=dict)
    noun: str = "dòng"  # dùng trong thông báo: "Đã lưu 1,234 dòng"

    @property
    def rows(self) -> int:
        return len(self.df)

    def write(self, path):
        """Ghi ra .xlsx hoặc .csv theo đuôi file."""
        return export_table(self.df, path, self.headers, self.sheet, self.info)
