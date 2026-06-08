from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ContemporaryTheme:
    bg: tuple[int, int, int] = (12, 13, 14)
    panel: tuple[int, int, int] = (22, 24, 25)
    panel_alt: tuple[int, int, int] = (27, 30, 31)
    panel_header: tuple[int, int, int] = (31, 34, 36)
    button: tuple[int, int, int] = (35, 38, 40)
    button_hover: tuple[int, int, int] = (45, 50, 52)
    button_active: tuple[int, int, int] = (38, 48, 53)
    field: tuple[int, int, int] = (16, 18, 19)
    field_alt: tuple[int, int, int] = (20, 22, 23)
    edge: tuple[int, int, int] = (77, 84, 87)
    edge_soft: tuple[int, int, int] = (49, 54, 56)
    text: tuple[int, int, int] = (234, 237, 234)
    text_muted: tuple[int, int, int] = (158, 165, 165)
    text_dim: tuple[int, int, int] = (103, 111, 112)
    accent: tuple[int, int, int] = (0, 165, 214)
    accent_soft: tuple[int, int, int] = (49, 118, 139)
    warning: tuple[int, int, int] = (220, 91, 75)
    shadow: tuple[int, int, int] = (0, 0, 0)


THEME = ContemporaryTheme()
RADIUS = 6
PANEL_RADIUS = 8
TAB_SIZE = 46
