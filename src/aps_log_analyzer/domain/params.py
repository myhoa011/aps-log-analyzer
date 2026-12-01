"""Tên tiếng Việt, đơn vị và nhóm của các cột (config/parameters.json)."""

from __future__ import annotations

from dataclasses import dataclass, field

from aps_log_analyzer.config import load_json, param_name


@dataclass
class ParamBook:
    params: dict[str, dict]
    groups: dict[str, list[str]] = field(default_factory=dict)  # tên nhóm -> các thông số cùng đại lượng

    @classmethod
    def load(cls, name: str = "parameters.json") -> "ParamBook":
        data = load_json(name)
        return cls(data.get("parameters", {}), data.get("groups", {}))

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

    def group_of(self, header: str) -> str | None:
        """Tên nhóm của một cột (vd 'Điện áp pha' cho VL1N), None nếu không thuộc nhóm nào."""
        name = param_name(header)
        return next((g for g, members in self.groups.items() if name in members), None)

    def group_columns(self, columns: list[str]) -> list[tuple[str | None, list[str]]]:
        """Gom các cột cùng nhóm lại, giữ thứ tự xuất hiện; cột không có nhóm đứng riêng.

        Trong mỗi nhóm, cột xếp theo thứ tự khai báo trong config (L1, L2, L3).
        """
        out: list[tuple[str | None, list[str]]] = []
        index: dict[str, int] = {}
        for col in columns:
            g = self.group_of(col)
            if g is None:
                out.append((None, [col]))
            elif g in index:
                out[index[g]][1].append(col)
            else:
                index[g] = len(out)
                out.append((g, [col]))
        for g, cols in out:
            if g is not None:
                order = self.groups[g]
                cols.sort(key=lambda c: order.index(param_name(c)))
        return out
