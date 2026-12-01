"""Keep the dependency direction between layers:

    app → ui → viewmodels → analysis / export / update → domain → data → config

A layer may import the layers below it, never above. Layers below ui must not use Qt,
so the logic is testable with plain pytest and reusable outside the UI (e.g. the CLI).
"""

import ast
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1] / "src" / "aps_log_analyzer"
LAYER = {"config": 0, "data": 1, "domain": 2, "analysis": 3, "export": 3, "update": 3, "viewmodels": 4, "ui": 5, "app": 6}
QT_FREE = {"config", "data", "domain", "analysis", "export", "update", "viewmodels"}
GUI_LIBS = ("PySide6", "pyqtgraph", "shiboken6")


def layer_of(path: Path) -> str | None:
    rel = path.relative_to(PKG).parts
    return "config" if rel == ("config.py",) else (rel[0] if rel[0] in LAYER else None)


def imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.append(node.module)
            if node.module == "aps_log_analyzer":  # from aps_log_analyzer import x
                out += [f"aps_log_analyzer.{a.name}" for a in node.names]
    return out


MODULES = [p for p in PKG.rglob("*.py") if layer_of(p)]


@pytest.mark.parametrize("path", MODULES, ids=lambda p: str(p.relative_to(PKG)))
def test_layer_direction(path):
    me = layer_of(path)
    for mod in imports(path):
        parts = mod.split(".")
        if parts[0] != "aps_log_analyzer" or len(parts) < 2 or parts[1] not in LAYER:
            continue
        assert LAYER[parts[1]] <= LAYER[me], f"{path.relative_to(PKG)} ({me}) must not import {mod}"


@pytest.mark.parametrize("path", [p for p in MODULES if layer_of(p) in QT_FREE], ids=lambda p: str(p.relative_to(PKG)))
def test_core_layers_do_not_use_qt(path):
    bad = [m for m in imports(path) if m.split(".")[0] in GUI_LIBS]
    assert not bad, f"{path.relative_to(PKG)} uses GUI libraries: {bad}"


def test_every_module_belongs_to_a_layer():
    stray = [p.relative_to(PKG) for p in PKG.rglob("*.py")
             if not layer_of(p) and p.name not in ("__init__.py", "__main__.py")]
    assert not stray, f"Modules outside the layers: {stray}"
