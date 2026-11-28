"""Tên tiếng Việt và đơn vị của các cột (config/parameters.json)."""

from __future__ import annotations

from dataclasses import dataclass

from aps_log_analyzer.config import load_json, param_name


@dataclass
class ParamBook:
    params: dict[str, dict]

    @classmethod
    def load(cls, name: str = "parameters.json") -> "ParamBook":
        return cls(load_json(name).get("parameters", {}))

    def info(self, header: str) -> dict:
        return self.params.get(param_name(header), {})

    def unit(self, header: str) -> str:
        """Đơn vị theo sách; nếu không có trong bảng thì lấy phần sau dấu '/' trong log."""
        info = self.info(header)
        if "unit" in info:
            return info["unit"]
        return header.split("/", 1)[1] if "/" in header else ""

    def title(self, header: str) -> str:
        """Tiêu đề cột ngắn: 'VL1N (V)'."""
        u = self.unit(header)
        return f"{param_name(header)} ({u})" if u else param_name(header)

    def tooltip(self, header: str) -> str:
        info = self.info(header)
        parts = [info.get("label", ""), info.get("note", ""), f"Tên cột trong log: {header}"]
        return "\n".join(p for p in parts if p)
