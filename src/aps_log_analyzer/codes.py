"""Giải mã OpState, mã lỗi, mã cảnh báo theo config/codes.json."""

from __future__ import annotations

from dataclasses import dataclass

from aps_log_analyzer.config import load_json

APS = "APS"


@dataclass
class CodeBook:
    tables: dict[str, dict[str, str]]

    @classmethod
    def load(cls, name: str = "codes.json") -> "CodeBook":
        data = load_json(name)
        return cls({k: v for k, v in data.items() if not k.startswith("_")})

    def name(self, table: str, code: int) -> str | None:
        return self.tables.get(table, {}).get(str(int(code)))

    def describe(self, table: str, code: int) -> str:
        """'78 – Driver L3', hoặc 'Mã 106 (chưa có mô tả)' nếu không có trong bảng."""
        code = int(code)
        n = self.name(table, code)
        return f"{code} – {n}" if n else f"Mã {code} (chưa có mô tả)"


def table_for(system: str, kind: str) -> str:
    """Bảng mã dùng cho một System và loại mã ('opstate', 'error', 'warning').

    APS dùng danh sách của inverter unit hoàn chỉnh; APU 1…6 dùng danh sách của inverter subunit.
    """
    unit = "aps" if system.strip().upper() == APS else "apu"
    return f"{unit}_{kind}"
