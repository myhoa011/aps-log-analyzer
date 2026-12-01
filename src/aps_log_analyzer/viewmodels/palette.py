"""Chart colours. Categorical palette checked for colour blindness (dataviz skill).

Colours follow the System (APU 1 is always blue…), not the display order, so views stay comparable.
"""

from __future__ import annotations

SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SYSTEM_COLOR = {"APU 1": SERIES[0], "APU 2": SERIES[1], "APU 3": SERIES[2], "APU 4": SERIES[3],
                "APU 5": SERIES[4], "APU 6": SERIES[5], "APS": SERIES[6]}
THRESHOLD_COLOR = "#B42318"  # 'critical' status colour, distinct from the data line colours
EVENT_COLOR = "#B42318"
FOCUS_COLOR = "#1F3864"  # theme navy


def system_color(system: str, i: int = 0) -> str:
    return SYSTEM_COLOR.get(system, SERIES[i % len(SERIES)])


def series_color(i: int) -> str:
    return SERIES[i % len(SERIES)]
