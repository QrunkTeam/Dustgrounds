from __future__ import annotations

from dataclasses import dataclass

import pygame

from .contemporary import RADIUS, THEME
from .elements import (
    CATEGORY_INFOS,
    ELEMENTS,
    ENERGY,
    GAS,
    LIQUID,
    POWDER,
    SOLID,
    Element,
    elements_for_category,
)


SPAWN_MENU = "spawn"
ADMIN_MENU = "admin"
TOOL_SPAWN = "spawn"
TOOL_VACUUM = "vacuum"
TOOL_MODES = (TOOL_SPAWN, TOOL_VACUUM)

PANEL_WIDTH = 252
BASE_HEIGHT = 720
TOP_HEIGHT = 48
FILTER_HEIGHT = 24
DETAIL_HEIGHT = 0
ACTION_HEIGHT = 0


@dataclass
class UIState:
    selected: Element
    brush_radius: int
    paused: bool
    rain_enabled: bool
    time_scale: float
    tool_mode: str = TOOL_SPAWN


@dataclass(frozen=True)
class SpawnCategory:
    name: str
    hint: str
    elements: tuple[Element, ...]


SPAWN_CATEGORIES = tuple(
    SpawnCategory(category.name, category.hint, elements_for_category(category.name))
    for category in CATEGORY_INFOS
)


class UI:
    def __init__(self) -> None:
        pygame.font.init()
        self.font = pygame.font.SysFont("Segoe UI", 14)
        self.title_font = pygame.font.SysFont("Segoe UI", 15, bold=True)
        self.small_font = pygame.font.SysFont("Segoe UI", 12)
        self.tiny_font = pygame.font.SysFont("Segoe UI", 11, bold=True)
        self.caption_font = pygame.font.SysFont("Segoe UI", 10)
        self._text_cache: dict[tuple[int, str, tuple[int, int, int]], pygame.Surface] = {}
        self._canvas_surface: pygame.Surface | None = None
        self._canvas_size: tuple[int, int] | None = None
        self._scaled_surface: pygame.Surface | None = None
        self._scaled_size: tuple[int, int] | None = None

        self.active_menu = SPAWN_MENU
        self.active_category_index = 1
        self.open_category_index: int | None = 1
        self.search_query = ""
        self.search_active = False
        self.spawn_scroll = 0
        self.max_spawn_scroll = 0
        self.category_content_height = 0
        self.scale = 1.0
        self.scale_x = 1.0
        self.scale_y = 1.0
        self.base_size = (1280, BASE_HEIGHT)
        self.screen_size = (1280, BASE_HEIGHT)
        self.compact_vertical = False

        self.panel_rect = pygame.Rect(0, 0, PANEL_WIDTH, BASE_HEIGHT)
        self.toolbar_rect = pygame.Rect(0, 0, 0, 0)
        self.tool_rects: dict[str, pygame.Rect] = {}
        self.spawn_tab_rect = pygame.Rect(0, 0, 0, 0)
        self.admin_tab_rect = pygame.Rect(0, 0, 0, 0)
        self.filter_rect = pygame.Rect(0, 0, 0, 0)
        self.close_rect = pygame.Rect(0, 0, 0, 0)
        self.list_rect = pygame.Rect(0, 0, 0, 0)
        self.detail_rect = pygame.Rect(0, 0, 0, 0)
        self.category_header_rects: dict[int, pygame.Rect] = {}
        self.category_item_rects: list[tuple[int, Element, pygame.Rect]] = []
        self.element_rects: dict[Element, pygame.Rect] = {}
        self.button_rects: dict[str, pygame.Rect] = {}
        self._build_layout(BASE_HEIGHT)

    def set_viewport(self, size: tuple[int, int]) -> None:
        width = max(1, size[0])
        height = max(1, size[1])
        target_scale = height / BASE_HEIGHT
        max_panel_scale = (width * 0.3) / PANEL_WIDTH
        scale = max(1.0, min(2.0, target_scale, max_panel_scale))
        base_width = max(PANEL_WIDTH + 300, round(width / scale))
        base_height = max(520, round(height / scale))

        if (
            self.base_size != (base_width, base_height)
            or self.screen_size != (width, height)
            or abs(self.scale - scale) > 0.001
        ):
            self.scale = scale
            self.base_size = (base_width, base_height)
            self.screen_size = (width, height)
            self.scale_x = width / base_width
            self.scale_y = height / base_height
            self._build_layout(base_height)

    def _to_base(self, pos: tuple[int, int]) -> tuple[int, int]:
        return round(pos[0] / self.scale_x), round(pos[1] / self.scale_y)

    def _build_layout(self, height: int) -> None:
        self.panel_rect = pygame.Rect(0, 0, PANEL_WIDTH, height)
        self.compact_vertical = height < 650
        toolbar_w = 80
        toolbar_h = 36
        toolbar_x = max(PANEL_WIDTH + 12, (self.base_size[0] - toolbar_w) // 2)
        self.toolbar_rect = pygame.Rect(toolbar_x, 10, toolbar_w, toolbar_h)
        tool_size = 28
        tool_gap = 8
        first_tool_x = self.toolbar_rect.x + 8
        tool_y = self.toolbar_rect.y + 4
        self.tool_rects = {
            mode: pygame.Rect(first_tool_x + index * (tool_size + tool_gap), tool_y, tool_size, tool_size)
            for index, mode in enumerate(TOOL_MODES)
        }
        self.spawn_tab_rect = pygame.Rect(10, 9, 30, 30)
        self.admin_tab_rect = pygame.Rect(46, 9, 30, 30)
        self.filter_rect = pygame.Rect(10, TOP_HEIGHT + 8, PANEL_WIDTH - 20, FILTER_HEIGHT)
        self.close_rect = pygame.Rect(self.filter_rect.right - 22, self.filter_rect.y + 4, 16, 16)

        self.detail_rect = pygame.Rect(0, height, 0, 0)
        self.list_rect = pygame.Rect(
            0,
            self.filter_rect.bottom + 8,
            PANEL_WIDTH,
            max(120, height - self.filter_rect.bottom - 12),
        )

        self.button_rects = {
            "spawn_clear_all": pygame.Rect(0, 0, 0, 0),
            "spawn_clear_liquids": pygame.Rect(0, 0, 0, 0),
            "spawn_clear_solids": pygame.Rect(0, 0, 0, 0),
            "clear_all": pygame.Rect(10, 96, PANEL_WIDTH - 20, 30),
            "clear_liquids": pygame.Rect(10, 132, PANEL_WIDTH - 20, 30),
            "clear_solids": pygame.Rect(10, 168, PANEL_WIDTH - 20, 30),
            "rain": pygame.Rect(10, 250, PANEL_WIDTH - 20, 28),
            "pause": pygame.Rect(10, 284, PANEL_WIDTH - 20, 28),
            "brush_minus": pygame.Rect(10, 378, 30, 28),
            "brush_plus": pygame.Rect(92, 378, 30, 28),
            "speed_minus": pygame.Rect(10, 462, 30, 28),
            "speed_plus": pygame.Rect(92, 462, 30, 28),
        }
        self._layout_category_lists()

    def _layout_category_lists(self) -> None:
        self.category_header_rects = {}
        self.category_item_rects = []
        self.element_rects = {}
        y = self.list_rect.y - self.spawn_scroll
        start_y = y
        header_h = 26 if self.compact_vertical else 28
        header_step = header_h + 4
        row_h = 24 if self.compact_vertical else 26
        row_step = row_h + 2
        if self.search_query.strip():
            header = pygame.Rect(10, y, PANEL_WIDTH - 20, header_h)
            self.category_header_rects[0] = header
            y += header_step
            for element in self._search_results():
                row = pygame.Rect(18, y, PANEL_WIDTH - 36, row_h)
                self.category_item_rects.append((0, element, row))
                self.element_rects[element] = row
                y += row_step
            y += 4
        else:
            for index, category in enumerate(SPAWN_CATEGORIES):
                header = pygame.Rect(10, y, PANEL_WIDTH - 20, header_h)
                self.category_header_rects[index] = header
                y += header_step
                if self.open_category_index == index:
                    for element in category.elements:
                        row = pygame.Rect(18, y, PANEL_WIDTH - 36, row_h)
                        self.category_item_rects.append((index, element, row))
                        self.element_rects[element] = row
                        y += row_step
                    y += 4
        self.category_content_height = y - start_y
        self.max_spawn_scroll = max(0, self.category_content_height - self.list_rect.height)
        if self.spawn_scroll > self.max_spawn_scroll:
            self.spawn_scroll = self.max_spawn_scroll
            self._layout_category_lists()

    def contains(self, pos: tuple[int, int]) -> bool:
        base_pos = self._to_base(pos)
        return self.panel_rect.collidepoint(base_pos) or self.toolbar_rect.collidepoint(base_pos)

    def handle_text_input(self, text: str) -> bool:
        if not self.search_active or self.active_menu != SPAWN_MENU:
            return False
        if text and text.isprintable():
            self.search_query = (self.search_query + text)[:40]
            self.spawn_scroll = 0
            self._layout_category_lists()
        return True

    def handle_keydown(self, event: pygame.event.Event) -> bool:
        if not self.search_active:
            return False
        if event.key == pygame.K_BACKSPACE:
            self.search_query = self.search_query[:-1]
            self.spawn_scroll = 0
            self._layout_category_lists()
        elif event.key == pygame.K_DELETE:
            self.search_query = ""
            self.spawn_scroll = 0
            self._layout_category_lists()
        elif event.key == pygame.K_ESCAPE:
            if self.search_query:
                self.search_query = ""
                self.spawn_scroll = 0
                self._layout_category_lists()
            else:
                self._set_search_active(False)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._set_search_active(False)
        return True

    def _set_search_active(self, active: bool) -> None:
        self.search_active = active and self.active_menu == SPAWN_MENU
        if self.search_active:
            pygame.key.start_text_input()
        else:
            pygame.key.stop_text_input()

    def _search_results(self) -> tuple[Element, ...]:
        query = self.search_query.strip().casefold()
        if not query:
            return ()
        matches: list[Element] = []
        for element in SPAWN_CATEGORIES[0].elements:
            info = ELEMENTS[element]
            haystack = f"{info.name} {info.category} {info.state} {info.description}".casefold()
            if query in haystack:
                matches.append(element)
        return tuple(matches)

    def handle_click(
        self,
        pos: tuple[int, int],
        *,
        world,
        selected: Element,
        brush_radius: int,
        paused: bool,
        rain_enabled: bool,
        time_scale: float,
        tool_mode: str = TOOL_SPAWN,
    ) -> UIState:
        pos = self._to_base(pos)
        def state() -> UIState:
            return UIState(selected, brush_radius, paused, rain_enabled, time_scale, tool_mode)

        for mode, rect in self.tool_rects.items():
            if rect.collidepoint(pos):
                tool_mode = mode
                self._set_search_active(False)
                return state()
        if self.toolbar_rect.collidepoint(pos):
            return state()

        if self.spawn_tab_rect.collidepoint(pos):
            self.active_menu = SPAWN_MENU
            return state()
        if self.admin_tab_rect.collidepoint(pos):
            self.active_menu = ADMIN_MENU
            self._set_search_active(False)
            return state()

        if self.active_menu == SPAWN_MENU:
            if self.close_rect.collidepoint(pos):
                if self.search_query or self.search_active:
                    self.search_query = ""
                    self._set_search_active(False)
                else:
                    self.open_category_index = None
                self.spawn_scroll = 0
                self._layout_category_lists()
                return state()

            if self.filter_rect.collidepoint(pos):
                self._set_search_active(True)
                return state()

            self._set_search_active(False)

            if self.list_rect.collidepoint(pos):
                for index, rect in self.category_header_rects.items():
                    if rect.collidepoint(pos):
                        if not self.search_query.strip():
                            self.active_category_index = index
                            self.open_category_index = None if self.open_category_index == index else index
                            self._layout_category_lists()
                        return state()

                for _, element, rect in self.category_item_rects:
                    if rect.collidepoint(pos):
                        selected = element
                        break

            if self.button_rects["spawn_clear_all"].collidepoint(pos):
                world.clear()
            elif self.button_rects["spawn_clear_liquids"].collidepoint(pos):
                world.clear_liquids()
            elif self.button_rects["spawn_clear_solids"].collidepoint(pos):
                world.clear_solids()

        elif self.active_menu == ADMIN_MENU:
            self._set_search_active(False)
            if self.button_rects["clear_all"].collidepoint(pos):
                world.clear()
            elif self.button_rects["clear_liquids"].collidepoint(pos):
                world.clear_liquids()
            elif self.button_rects["clear_solids"].collidepoint(pos):
                world.clear_solids()
            elif self.button_rects["rain"].collidepoint(pos):
                rain_enabled = not rain_enabled
            elif self.button_rects["pause"].collidepoint(pos):
                paused = not paused
            elif self.button_rects["brush_minus"].collidepoint(pos):
                brush_radius = max(1, brush_radius - 1)
            elif self.button_rects["brush_plus"].collidepoint(pos):
                brush_radius = min(30, brush_radius + 1)
            elif self.button_rects["speed_minus"].collidepoint(pos):
                time_scale = max(0.25, time_scale - 0.25)
            elif self.button_rects["speed_plus"].collidepoint(pos):
                time_scale = min(4.0, time_scale + 0.25)

        return state()

    def handle_wheel(self, button: int) -> None:
        if self.active_menu != SPAWN_MENU:
            return
        delta = -64 if button == 4 else 64
        self.spawn_scroll = max(0, min(self.max_spawn_scroll, self.spawn_scroll + delta))
        self._layout_category_lists()

    def draw(
        self,
        screen: pygame.Surface,
        *,
        selected: Element,
        brush_radius: int,
        paused: bool,
        rain_enabled: bool,
        time_scale: float,
        fps: float,
        tool_mode: str = TOOL_SPAWN,
    ) -> None:
        self.set_viewport(screen.get_size())

        mouse = self._to_base(pygame.mouse.get_pos())
        native_size = self.base_size == screen.get_size()
        if native_size:
            target = screen
        else:
            if self._canvas_surface is None or self._canvas_size != self.base_size:
                self._canvas_size = self.base_size
                self._canvas_surface = pygame.Surface(self.base_size, pygame.SRCALPHA)
            self._canvas_surface.fill((0, 0, 0, 0))
            target = self._canvas_surface

        self._draw_ui_contents(
            target,
            mouse,
            selected=selected,
            brush_radius=brush_radius,
            paused=paused,
            rain_enabled=rain_enabled,
            time_scale=time_scale,
            fps=fps,
            tool_mode=tool_mode,
        )

        if not native_size:
            if self._scaled_surface is None or self._scaled_size != screen.get_size():
                self._scaled_size = screen.get_size()
                self._scaled_surface = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            pygame.transform.smoothscale(target, screen.get_size(), self._scaled_surface)
            screen.blit(self._scaled_surface, (0, 0))

    def _draw_ui_contents(
        self,
        screen: pygame.Surface,
        mouse: tuple[int, int],
        *,
        selected: Element,
        brush_radius: int,
        paused: bool,
        rain_enabled: bool,
        time_scale: float,
        fps: float,
        tool_mode: str,
    ) -> None:
        self._draw_panel_backing(screen)
        self._draw_top_tabs(screen, mouse)
        if self.active_menu == SPAWN_MENU:
            self._draw_spawn_catalog(screen, mouse, selected)
        else:
            self._draw_admin_catalog(screen, mouse, brush_radius, paused, rain_enabled, time_scale)
        self._draw_toolbar(screen, mouse, tool_mode)
        self._draw_hud(screen, paused, rain_enabled, time_scale, fps)

    def _draw_panel_backing(self, screen: pygame.Surface) -> None:
        pygame.draw.rect(screen, (2, 3, 3), self.panel_rect)
        pygame.draw.line(screen, (20, 22, 22), (PANEL_WIDTH - 1, 0), (PANEL_WIDTH - 1, self.panel_rect.height))
        pygame.draw.line(screen, (14, 15, 15), (10, TOP_HEIGHT), (PANEL_WIDTH - 10, TOP_HEIGHT))

    def _draw_top_tabs(self, screen: pygame.Surface, mouse: tuple[int, int]) -> None:
        self._top_square(screen, self.spawn_tab_rect, self.active_menu == SPAWN_MENU, mouse, "spawn")
        self._top_square(screen, self.admin_tab_rect, self.active_menu == ADMIN_MENU, mouse, "admin")
        title = "Spawn" if self.active_menu == SPAWN_MENU else "Admin"
        subtitle = "materials" if self.active_menu == SPAWN_MENU else "controls"
        self._text(screen, title, (92, 10), THEME.text, self.title_font)
        self._text(screen, subtitle, (93, 28), THEME.text_dim, self.caption_font)

    def _top_square(self, screen: pygame.Surface, rect: pygame.Rect, active: bool, mouse: tuple[int, int], kind: str) -> None:
        hover = rect.collidepoint(mouse)
        fill = (10, 11, 11) if active else ((7, 8, 8) if hover else (2, 3, 3))
        edge = (80, 84, 82) if active else ((38, 42, 42) if hover else (18, 20, 20))
        pygame.draw.rect(screen, fill, rect, border_radius=3)
        pygame.draw.rect(screen, edge, rect, width=1, border_radius=3)
        if kind == "spawn":
            self._draw_spawn_mark(screen, rect, THEME.text if active else THEME.text_muted)
        else:
            self._draw_admin_mark(screen, rect, THEME.text if active else THEME.text_muted)

    def _draw_toolbar(self, screen: pygame.Surface, mouse: tuple[int, int], tool_mode: str) -> None:
        pygame.draw.rect(screen, (2, 3, 3), self.toolbar_rect, border_radius=4)
        pygame.draw.rect(screen, (31, 35, 35), self.toolbar_rect, width=1, border_radius=4)

        hover_mode = ""
        for mode, rect in self.tool_rects.items():
            active = mode == tool_mode
            hover = rect.collidepoint(mouse)
            if hover:
                hover_mode = mode
            fill = (21, 25, 25) if active else ((12, 14, 14) if hover else (4, 5, 5))
            edge = THEME.accent_soft if active else ((57, 63, 63) if hover else (20, 22, 22))
            pygame.draw.rect(screen, fill, rect, border_radius=3)
            pygame.draw.rect(screen, edge, rect, width=1, border_radius=3)
            if active:
                pygame.draw.line(screen, THEME.accent, (rect.x + 7, rect.bottom - 3), (rect.right - 7, rect.bottom - 3), 1)
            self._draw_tool_icon(screen, rect, mode, THEME.text if active or hover else THEME.text_muted)

        if hover_mode:
            label = {"spawn": "Spawn", "vacuum": "Vacuum"}[hover_mode]
            text = self._render_text(label, THEME.text_muted, self.caption_font)
            bubble = text.get_rect(midtop=(self.toolbar_rect.centerx, self.toolbar_rect.bottom + 5)).inflate(12, 6)
            pygame.draw.rect(screen, (3, 4, 4), bubble, border_radius=3)
            pygame.draw.rect(screen, (30, 34, 34), bubble, width=1, border_radius=3)
            screen.blit(text, text.get_rect(center=bubble.center))

    def _draw_tool_icon(self, screen: pygame.Surface, rect: pygame.Rect, mode: str, color: tuple[int, int, int]) -> None:
        cx, cy = rect.center
        if mode == TOOL_SPAWN:
            points = (
                (rect.x + 8, rect.y + 5),
                (rect.x + 8, rect.y + 22),
                (rect.x + 12, rect.y + 18),
                (rect.x + 15, rect.y + 24),
                (rect.x + 18, rect.y + 22),
                (rect.x + 15, rect.y + 16),
                (rect.x + 21, rect.y + 16),
            )
            pygame.draw.polygon(screen, color, points)
        elif mode == TOOL_VACUUM:
            pygame.draw.circle(screen, color, (cx + 3, cy), 7, width=2)
            pygame.draw.line(screen, color, (rect.x + 6, cy - 7), (cx - 2, cy - 2), 2)
            pygame.draw.line(screen, color, (rect.x + 6, cy + 7), (cx - 2, cy + 2), 2)
            pygame.draw.line(screen, color, (rect.x + 5, cy), (cx - 4, cy), 1)
            pygame.draw.circle(screen, color, (rect.right - 7, cy), 2)

    def _draw_spawn_catalog(self, screen: pygame.Surface, mouse: tuple[int, int], selected: Element) -> None:
        category = SPAWN_CATEGORIES[self.active_category_index]
        self._draw_filter(screen, category.name, category.hint)
        self._draw_category_lists(screen, mouse, selected)

    def _draw_filter(self, screen: pygame.Surface, label: str, hint: str) -> None:
        pygame.draw.rect(screen, (4, 5, 5), self.filter_rect)
        edge = (72, 78, 76) if self.search_active else (20, 23, 23)
        pygame.draw.rect(screen, edge, self.filter_rect, width=1)
        pygame.draw.circle(screen, (65, 68, 67), (self.filter_rect.x + 14, self.filter_rect.centery), 5, width=1)
        pygame.draw.line(
            screen,
            (65, 68, 67),
            (self.filter_rect.x + 18, self.filter_rect.centery + 4),
            (self.filter_rect.x + 22, self.filter_rect.centery + 8),
            1,
        )
        if self.search_query:
            filter_text = self.search_query
            filter_color = THEME.text
        else:
            filter_text = "search"
            filter_color = THEME.text_dim
        if self.search_active:
            filter_text = f"{filter_text}_"
        self._text_ellipsis(screen, filter_text, (self.filter_rect.x + 30, self.filter_rect.y + 5), self.filter_rect.width - 78, filter_color, self.small_font)
        right_text = str(len(self._search_results()) if self.search_query.strip() else len(SPAWN_CATEGORIES[self.active_category_index].elements))
        self._text(screen, right_text, (self.filter_rect.right - 42, self.filter_rect.y + 7), THEME.text_dim, self.caption_font)
        pygame.draw.rect(screen, (4, 5, 5), self.close_rect)
        self._draw_x(screen, self.close_rect, THEME.text_muted)

    def _draw_category_lists(self, screen: pygame.Surface, mouse: tuple[int, int], selected: Element) -> None:
        previous_clip = screen.get_clip()
        screen.set_clip(self.list_rect)
        for index, header in self.category_header_rects.items():
            category = SPAWN_CATEGORIES[index]
            if header.bottom < self.list_rect.y or header.y > self.list_rect.bottom:
                continue
            self._draw_category_header(screen, header, index, category, mouse)

        for _, element, row in self.category_item_rects:
            if row.bottom < self.list_rect.y or row.y > self.list_rect.bottom:
                continue
            self._draw_element_row(screen, row, element, element == selected, row.collidepoint(mouse))
        if self.search_query.strip() and not self.category_item_rects:
            self._text(screen, "No matches", (20, self.list_rect.y + 42), THEME.text_dim, self.small_font)
        screen.set_clip(previous_clip)
        self._draw_scrollbar(screen)

    def _draw_category_header(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        index: int,
        category: SpawnCategory,
        mouse: tuple[int, int],
    ) -> None:
        open_now = self.open_category_index == index
        active = bool(self.search_query.strip()) or self.active_category_index == index
        hover = rect.collidepoint(mouse)
        fill = (9, 10, 10) if open_now else ((6, 7, 7) if hover else (2, 3, 3))
        pygame.draw.rect(screen, fill, rect)
        if active:
            pygame.draw.line(screen, (92, 96, 94), (rect.x, rect.y + 5), (rect.x, rect.bottom - 5))

        icon_rect = pygame.Rect(rect.x + 8, rect.y + 5, 18, 18)
        self._draw_category_icon(screen, icon_rect, index, active or open_now)
        arrow_x = rect.right - 13
        if open_now:
            points = ((arrow_x - 4, rect.centery - 2), (arrow_x + 4, rect.centery - 2), (arrow_x, rect.centery + 3))
        else:
            points = ((arrow_x - 2, rect.centery - 5), (arrow_x - 2, rect.centery + 5), (arrow_x + 4, rect.centery))
        pygame.draw.polygon(screen, THEME.text_muted, points)
        label = "Results" if self.search_query.strip() else category.name
        count = len(self._search_results()) if self.search_query.strip() else len(category.elements)
        self._text(screen, label, (rect.x + 32, rect.y + 6), THEME.text_muted if not active else THEME.text, self.small_font)
        self._text(screen, str(count), (rect.right - 38, rect.y + 7), THEME.text_dim, self.caption_font)

    def _draw_element_row(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        element: Element,
        active: bool,
        hover: bool,
    ) -> None:
        info = ELEMENTS[element]
        fill = self._shift(info.swatch, 12, 12, 12) if hover else info.swatch
        text_color = self._contrast_text(fill)
        pygame.draw.rect(screen, fill, rect)
        if active:
            pygame.draw.rect(screen, text_color, rect, width=1)
        self._text_ellipsis(screen, info.name, (rect.x + 8, rect.y + 5), rect.width - 58, text_color, self.caption_font)
        right_text = info.hotkey or self._state_code(info.state)
        right = self._render_text(right_text, text_color, self.caption_font)
        screen.blit(right, (rect.right - right.get_width() - 8, rect.y + 5))

    def _draw_scrollbar(self, screen: pygame.Surface) -> None:
        if self.max_spawn_scroll <= 0:
            return
        track = pygame.Rect(PANEL_WIDTH - 7, self.list_rect.y + 4, 3, self.list_rect.height - 8)
        pygame.draw.rect(screen, (13, 15, 16), track, border_radius=2)
        knob_h = max(28, round(track.height * (self.list_rect.height / self.category_content_height)))
        knob_y = track.y + round((track.height - knob_h) * (self.spawn_scroll / self.max_spawn_scroll))
        pygame.draw.rect(screen, (115, 123, 122), (track.x, knob_y, track.width, knob_h), border_radius=2)

    def _draw_selected_material(self, screen: pygame.Surface, selected: Element) -> None:
        info = ELEMENTS[selected]
        rect = self.detail_rect
        fill = info.swatch
        text_color = self._contrast_text(fill)
        pygame.draw.rect(screen, fill, rect)
        self._text_ellipsis(screen, info.name, (rect.x + 8, rect.y + 7), rect.width - 82, text_color, self.small_font)
        self._text(screen, self._state_code(info.state), (rect.right - 48, rect.y + 9), text_color, self.tiny_font)
        self._text(screen, f"{info.density} kg/m3", (rect.x + 8, rect.y + 25), text_color, self.caption_font)

    def _draw_spawn_actions(self, screen: pygame.Surface, mouse: tuple[int, int]) -> None:
        return

    def _draw_admin_catalog(
        self,
        screen: pygame.Surface,
        mouse: tuple[int, int],
        brush_radius: int,
        paused: bool,
        rain_enabled: bool,
        time_scale: float,
    ) -> None:
        self._section_title(screen, "World", 72)
        self._button(screen, self.button_rects["clear_all"], "Clear Everything", mouse, danger=True)
        self._button(screen, self.button_rects["clear_liquids"], "Clear Liquids", mouse)
        self._button(screen, self.button_rects["clear_solids"], "Clear Solids", mouse)

        self._section_title(screen, "Simulation", 226)
        self._toggle(screen, self.button_rects["rain"], "Rain", rain_enabled, mouse)
        self._toggle(screen, self.button_rects["pause"], "Pause", paused, mouse)

        self._section_title(screen, "Brush", 354)
        self._number_control(
            screen,
            self.button_rects["brush_minus"],
            self.button_rects["brush_plus"],
            f"{brush_radius}",
            "radius",
            mouse,
        )

        self._section_title(screen, "Time", 438)
        self._number_control(
            screen,
            self.button_rects["speed_minus"],
            self.button_rects["speed_plus"],
            f"{time_scale:.2g}x",
            "speed",
            mouse,
        )

    def _section_title(self, screen: pygame.Surface, label: str, y: int) -> None:
        self._text(screen, label.upper(), (10, y), THEME.text_dim, self.tiny_font)
        pygame.draw.line(screen, (16, 18, 18), (10, y + 18), (PANEL_WIDTH - 10, y + 18))

    def _draw_hud(
        self,
        screen: pygame.Surface,
        paused: bool,
        rain_enabled: bool,
        time_scale: float,
        fps: float,
    ) -> None:
        state = "paused" if paused else "live"
        env = "rain" if rain_enabled else "dry"
        text = f"{time_scale:.2g}x  {fps:04.1f}fps  {state}  {env}"
        surface = self._render_text(text, THEME.text_dim, self.caption_font)
        screen.blit(surface, (screen.get_width() - surface.get_width() - 14, 12))

    def _hud_panel(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(screen, (5, 6, 6), rect, border_radius=5)
        pygame.draw.rect(screen, (32, 36, 37), rect, width=1, border_radius=5)

    def _hud_chip(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        value: str,
        label: str,
        color: tuple[int, int, int],
    ) -> None:
        pygame.draw.rect(screen, (3, 4, 4), rect, border_radius=4)
        pygame.draw.rect(screen, (24, 28, 28), rect, width=1, border_radius=4)
        pygame.draw.circle(screen, color, (rect.x + 8, rect.centery), 3)
        self._text(screen, value, (rect.x + 16, rect.y + 3), THEME.text_muted, self.caption_font)
        self._text(screen, label, (rect.right - 25, rect.y + 3), THEME.text_dim, self.caption_font)

    def _button(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        mouse: tuple[int, int],
        *,
        danger: bool = False,
    ) -> None:
        hover = rect.collidepoint(mouse)
        fill = (19, 22, 22) if hover else (10, 12, 12)
        edge = THEME.warning if danger and hover else ((65, 70, 69) if hover else (32, 36, 37))
        pygame.draw.rect(screen, fill, rect, border_radius=4)
        pygame.draw.rect(screen, edge, rect, width=1, border_radius=4)
        if danger:
            pygame.draw.rect(screen, THEME.warning, (rect.x, rect.y + 6, 3, rect.height - 12), border_radius=2)
        text = self._render_text(label, THEME.text, self.small_font)
        screen.blit(text, text.get_rect(center=rect.center))

    def _toggle(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        active: bool,
        mouse: tuple[int, int],
    ) -> None:
        hover = rect.collidepoint(mouse)
        fill = (18, 22, 22) if active else ((15, 18, 18) if hover else (8, 10, 10))
        pygame.draw.rect(screen, fill, rect, border_radius=4)
        pygame.draw.rect(screen, (70, 77, 76) if active else (35, 40, 40), rect, width=1, border_radius=4)
        track = pygame.Rect(rect.right - 54, rect.y + 9, 36, 16)
        pygame.draw.rect(screen, (76, 89, 92) if active else (5, 6, 6), track, border_radius=8)
        knob_x = track.right - 14 if active else track.x + 2
        pygame.draw.circle(screen, THEME.text if active else THEME.text_muted, (knob_x + 6, track.centery), 6)
        self._text(screen, label, (rect.x + 14, rect.y + 8), THEME.text, self.small_font)

    def _number_control(
        self,
        screen: pygame.Surface,
        minus_rect: pygame.Rect,
        plus_rect: pygame.Rect,
        value: str,
        label: str,
        mouse: tuple[int, int],
    ) -> None:
        self._button(screen, minus_rect, "-", mouse)
        self._button(screen, plus_rect, "+", mouse)
        value_rect = pygame.Rect(minus_rect.right + 10, minus_rect.y, 60, minus_rect.height)
        pygame.draw.rect(screen, (5, 6, 6), value_rect, border_radius=4)
        pygame.draw.rect(screen, (32, 36, 37), value_rect, width=1, border_radius=4)
        number = self._render_text(value, THEME.text, self.font)
        screen.blit(number, number.get_rect(center=value_rect.center))
        self._text(screen, label, (plus_rect.right + 14, minus_rect.y + 8), THEME.text_muted, self.small_font)

    def _action_button(self, screen: pygame.Surface, rect: pygame.Rect, top: str, bottom: str, mouse: tuple[int, int], icon: str) -> None:
        hover = rect.collidepoint(mouse)
        pygame.draw.rect(screen, (17, 20, 20) if hover else (6, 7, 7), rect, border_radius=4)
        pygame.draw.rect(screen, (58, 64, 64) if hover else (28, 32, 33), rect, width=1, border_radius=4)
        self._draw_action_icon(screen, pygame.Rect(rect.x + 8, rect.y + 9, 16, 16), icon, THEME.text if hover else THEME.text_dim)
        self._text(screen, top, (rect.x + 30, rect.y + 5), THEME.text, self.caption_font)
        self._text(screen, bottom, (rect.x + 30, rect.y + 19), THEME.text_dim, self.caption_font)

    def _draw_action_icon(self, screen: pygame.Surface, rect: pygame.Rect, icon: str, color: tuple[int, int, int]) -> None:
        if icon == "drop":
            pygame.draw.circle(screen, color, (rect.centerx, rect.y + 10), 5)
            pygame.draw.polygon(screen, color, ((rect.centerx, rect.y + 1), (rect.x + 4, rect.y + 10), (rect.right - 4, rect.y + 10)))
        elif icon == "block":
            pygame.draw.rect(screen, color, rect.inflate(-4, -4), width=2)
            pygame.draw.line(screen, color, (rect.x + 4, rect.bottom - 4), (rect.right - 4, rect.y + 4), 2)
        else:
            pygame.draw.line(screen, color, (rect.x + 4, rect.y + 5), (rect.right - 4, rect.y + 5), 2)
            pygame.draw.rect(screen, color, (rect.x + 6, rect.y + 6, rect.width - 12, rect.height - 5), width=2)

    def _draw_spawn_mark(self, screen: pygame.Surface, rect: pygame.Rect, color: tuple[int, int, int]) -> None:
        cx, cy = rect.center
        pygame.draw.rect(screen, color, (cx - 9, cy + 5, 18, 3))
        pygame.draw.circle(screen, color, (cx - 6, cy - 3), 3)
        pygame.draw.circle(screen, color, (cx + 1, cy - 5), 3)
        pygame.draw.circle(screen, color, (cx + 7, cy - 1), 3)

    def _draw_admin_mark(self, screen: pygame.Surface, rect: pygame.Rect, color: tuple[int, int, int]) -> None:
        cx, cy = rect.center
        pygame.draw.circle(screen, color, (cx, cy), 12, width=2)
        for angle in range(0, 360, 60):
            vector = pygame.math.Vector2(0, -1).rotate(angle)
            pygame.draw.line(
                screen,
                color,
                (round(cx + vector.x * 9), round(cy + vector.y * 9)),
                (round(cx + vector.x * 15), round(cy + vector.y * 15)),
                2,
            )
        pygame.draw.circle(screen, color, (cx, cy), 4)

    def _draw_category_icon(self, screen: pygame.Surface, rect: pygame.Rect, index: int, active: bool) -> None:
        color = THEME.text if active else THEME.text_muted
        cx, cy = rect.center
        if index == 0:
            pygame.draw.circle(screen, color, (cx - 4, cy - 3), 3)
            pygame.draw.circle(screen, color, (cx + 4, cy - 3), 3)
            pygame.draw.polygon(screen, color, ((cx - 8, cy + 1), (cx + 8, cy + 1), (cx, cy + 8)))
        elif index == 1:
            pygame.draw.line(screen, color, (cx - 6, cy - 5), (cx + 6, cy + 5), 2)
            pygame.draw.line(screen, color, (cx + 5, cy - 6), (cx - 6, cy + 6), 2)
        elif index == 2:
            pygame.draw.circle(screen, color, (cx, cy + 3), 6, width=2)
            pygame.draw.polygon(screen, color, ((cx, cy - 8), (cx - 6, cy + 2), (cx + 6, cy + 2)))
        elif index == 3:
            pygame.draw.circle(screen, color, (cx - 5, cy + 1), 4, width=2)
            pygame.draw.circle(screen, color, (cx + 3, cy - 2), 5, width=2)
        elif index == 4:
            pygame.draw.rect(screen, color, (cx - 7, cy - 6, 14, 12), width=2)
            pygame.draw.line(screen, color, (cx - 5, cy + 6), (cx + 6, cy - 5), 2)
        elif index == 5:
            pygame.draw.circle(screen, color, (cx, cy), 6, width=2)
            pygame.draw.line(screen, color, (cx - 7, cy), (cx + 7, cy), 2)
        elif index == 6:
            pygame.draw.circle(screen, color, (cx, cy - 5), 3)
            pygame.draw.polygon(screen, color, ((cx - 7, cy + 8), (cx, cy - 1), (cx + 7, cy + 8)))
        elif index == 7:
            pygame.draw.rect(screen, color, (cx - 6, cy - 7, 12, 14), width=2)
            pygame.draw.line(screen, color, (cx - 3, cy - 1), (cx + 4, cy - 1), 1)
        elif index == 9:
            pygame.draw.line(screen, color, (cx - 7, cy + 7), (cx + 5, cy - 5), 2)
            pygame.draw.rect(screen, color, (cx + 1, cy - 10, 10, 6), width=2)
            pygame.draw.line(screen, color, (cx - 8, cy + 8), (cx - 5, cy + 5), 2)
        else:
            pygame.draw.polygon(screen, color, ((cx, cy - 8), (cx + 7, cy), (cx, cy + 8), (cx - 7, cy)))

    def _draw_material_icon(self, screen: pygame.Surface, rect: pygame.Rect, element: Element) -> None:
        if element == Element.SAND:
            self._draw_sand_icon(screen, rect)
        elif element == Element.WATER:
            self._draw_water_icon(screen, rect)
        elif element == Element.LAVA:
            self._draw_lava_icon(screen, rect)
        elif element == Element.DIRT:
            self._draw_dirt_icon(screen, rect)
        elif element == Element.FIRE_EXTINGUISHER:
            self._draw_fire_extinguisher_icon(screen, rect)
        else:
            self._draw_generic_material_icon(screen, rect, element)

    def _draw_element_swatch(self, screen: pygame.Surface, rect: pygame.Rect, element: Element, label: str = "") -> None:
        color = ELEMENTS[element].swatch
        pygame.draw.rect(screen, color, rect)
        pygame.draw.rect(screen, (26, 29, 29), rect, width=1)
        if label:
            text_color = self._contrast_text(color)
            text = self._render_text(label[:2].upper(), text_color, self.caption_font)
            screen.blit(text, text.get_rect(center=rect.center))

    def _draw_generic_material_icon(self, screen: pygame.Surface, rect: pygame.Rect, element: Element) -> None:
        info = ELEMENTS[element]
        base = info.swatch
        dark = self._shift(base, -42, -42, -42)
        light = self._shift(base, 42, 42, 42)
        pygame.draw.rect(screen, (2, 3, 4), rect, border_radius=4)
        if info.state == POWDER:
            self._pixel(screen, rect, 2, 9, 9, 2, dark)
            self._pixel(screen, rect, 3, 7, 7, 2, base)
            self._pixel(screen, rect, 5, 5, 4, 2, light)
            self._pixel(screen, rect, 4, 4, 1, 1, light)
            self._pixel(screen, rect, 8, 3, 1, 1, base)
        elif info.state == LIQUID:
            self._pixel(screen, rect, 2, 8, 9, 3, dark)
            self._pixel(screen, rect, 2, 6, 9, 2, base)
            self._pixel(screen, rect, 3, 5, 7, 1, light)
            self._pixel(screen, rect, 4, 7, 2, 1, light)
            self._pixel(screen, rect, 8, 6, 1, 1, light)
        elif info.state == GAS:
            pygame.draw.circle(screen, (*base, 255), (rect.x + rect.width // 2, rect.y + rect.height // 2), max(4, rect.width // 4), width=2)
            pygame.draw.circle(screen, light, (rect.x + rect.width // 3, rect.y + rect.height // 3), max(2, rect.width // 7), width=1)
            pygame.draw.circle(screen, dark, (rect.right - rect.width // 3, rect.bottom - rect.height // 3), max(2, rect.width // 8), width=1)
        elif info.state == ENERGY:
            self._pixel(screen, rect, 6, 1, 1, 3, light)
            self._pixel(screen, rect, 4, 4, 5, 4, base)
            self._pixel(screen, rect, 3, 7, 7, 3, dark)
            self._pixel(screen, rect, 6, 5, 2, 3, light)
        else:
            self._pixel(screen, rect, 2, 2, 9, 9, dark)
            self._pixel(screen, rect, 3, 2, 7, 2, light)
            self._pixel(screen, rect, 3, 4, 7, 6, base)
            self._pixel(screen, rect, 7, 5, 3, 1, dark)
            self._pixel(screen, rect, 4, 8, 3, 1, light)
        pygame.draw.rect(screen, (35, 40, 41), rect, width=1, border_radius=4)

    def _draw_sand_icon(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        self._pixel(screen, rect, 2, 9, 9, 2, (139, 113, 64))
        self._pixel(screen, rect, 3, 7, 7, 2, (166, 137, 76))
        self._pixel(screen, rect, 5, 5, 4, 2, (202, 173, 102))
        self._pixel(screen, rect, 6, 3, 2, 2, (222, 194, 122))
        self._pixel(screen, rect, 4, 3, 1, 1, (222, 194, 122))
        self._pixel(screen, rect, 9, 6, 1, 1, (214, 180, 89))

    def _draw_water_icon(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        for args, color in (
            ((2, 9, 9, 2), (24, 71, 105)),
            ((2, 7, 9, 2), (34, 98, 142)),
            ((3, 5, 7, 2), (55, 125, 171)),
            ((4, 4, 5, 1), (67, 149, 191)),
            ((5, 2, 3, 2), (74, 162, 201)),
        ):
            self._pixel(screen, rect, *args, color)
        self._pixel(screen, rect, 4, 6, 2, 1, (119, 199, 224))
        self._pixel(screen, rect, 8, 5, 1, 1, (119, 199, 224))

    def _draw_lava_icon(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        self._pixel(screen, rect, 2, 9, 9, 2, (83, 27, 19))
        self._pixel(screen, rect, 3, 7, 7, 2, (135, 40, 20))
        self._pixel(screen, rect, 4, 5, 5, 2, (208, 65, 22))
        self._pixel(screen, rect, 5, 3, 3, 2, (246, 105, 25))
        self._pixel(screen, rect, 6, 1, 1, 3, (255, 210, 85))
        self._pixel(screen, rect, 5, 9, 2, 1, (255, 163, 47))

    def _draw_dirt_icon(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        self._pixel(screen, rect, 2, 3, 9, 8, (62, 45, 31))
        self._pixel(screen, rect, 3, 2, 7, 2, (101, 75, 48))
        self._pixel(screen, rect, 2, 6, 9, 2, (83, 61, 40))
        self._pixel(screen, rect, 5, 4, 2, 2, (137, 105, 68))
        self._pixel(screen, rect, 8, 7, 2, 1, (121, 90, 55))
        self._pixel(screen, rect, 4, 9, 5, 1, (52, 39, 31))

    def _draw_fire_extinguisher_icon(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(screen, (2, 3, 4), rect, border_radius=4)
        self._pixel(screen, rect, 5, 2, 3, 1, (213, 218, 214))
        self._pixel(screen, rect, 6, 3, 1, 1, (236, 240, 238))
        self._pixel(screen, rect, 4, 4, 5, 7, (141, 16, 24))
        self._pixel(screen, rect, 5, 4, 2, 7, (215, 37, 42))
        self._pixel(screen, rect, 7, 5, 1, 5, (96, 12, 19))
        self._pixel(screen, rect, 4, 11, 5, 1, (65, 10, 14))
        self._pixel(screen, rect, 7, 2, 3, 1, (35, 37, 40))
        self._pixel(screen, rect, 9, 1, 2, 1, (217, 222, 220))
        self._pixel(screen, rect, 9, 2, 2, 1, (33, 34, 37))
        self._pixel(screen, rect, 10, 3, 1, 1, (235, 244, 242))
        pygame.draw.rect(screen, (35, 40, 41), rect, width=1, border_radius=4)

    def _pixel(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        x: int,
        y: int,
        w: int,
        h: int,
        color: tuple[int, int, int],
    ) -> None:
        size = max(1, min(rect.width, rect.height) // 14)
        ox = rect.centerx - size * 6
        oy = rect.centery - size * 6
        pygame.draw.rect(screen, color, (ox + x * size, oy + y * size, w * size, h * size))

    def _mini_stat(self, screen: pygame.Surface, rect: pygame.Rect, value: str, label: str) -> None:
        pygame.draw.rect(screen, (3, 4, 4), rect, border_radius=3)
        pygame.draw.rect(screen, (24, 28, 29), rect, width=1, border_radius=3)
        self._text(screen, value, (rect.x + 5, rect.y + 1), THEME.text_muted, self.caption_font)
        self._text(screen, label, (rect.x + 33, rect.y + 1), THEME.text_dim, self.caption_font)

    def _draw_wrapped_text(
        self,
        screen: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        color: tuple[int, int, int],
        font: pygame.font.Font,
        *,
        max_lines: int,
    ) -> None:
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if font.size(candidate)[0] <= rect.width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)

        y = rect.y
        for line in lines[:max_lines]:
            self._text(screen, line, (rect.x, y), color, font)
            y += font.get_linesize()

    def _draw_x(self, screen: pygame.Surface, rect: pygame.Rect, color: tuple[int, int, int]) -> None:
        pygame.draw.line(screen, color, (rect.x + 5, rect.y + 5), (rect.right - 6, rect.bottom - 6), 2)
        pygame.draw.line(screen, color, (rect.right - 6, rect.y + 5), (rect.x + 5, rect.bottom - 6), 2)

    def _state_color(self, state: str) -> tuple[int, int, int]:
        if state == POWDER:
            return (212, 178, 100)
        if state == LIQUID:
            return (86, 164, 216)
        if state == GAS:
            return (163, 181, 187)
        if state == SOLID:
            return (150, 157, 152)
        if state == ENERGY:
            return (246, 124, 65)
        return THEME.text_dim

    def _contrast_text(self, color: tuple[int, int, int]) -> tuple[int, int, int]:
        luminance = color[0] * 0.299 + color[1] * 0.587 + color[2] * 0.114
        return (8, 9, 9) if luminance > 145 else (244, 246, 244)

    def _state_code(self, state: str) -> str:
        if state == POWDER:
            return "PWD"
        if state == LIQUID:
            return "LIQ"
        if state == GAS:
            return "GAS"
        if state == SOLID:
            return "SOL"
        if state == ENERGY:
            return "HEAT"
        return state[:4].upper()

    def _shift(self, color: tuple[int, int, int], r: int, g: int, b: int) -> tuple[int, int, int]:
        return (
            max(0, min(255, color[0] + r)),
            max(0, min(255, color[1] + g)),
            max(0, min(255, color[2] + b)),
        )

    def _text_ellipsis(
        self,
        screen: pygame.Surface,
        text: str,
        pos: tuple[int, int],
        max_width: int,
        color: tuple[int, int, int],
        font: pygame.font.Font,
    ) -> None:
        if font.size(text)[0] <= max_width:
            self._text(screen, text, pos, color, font)
            return
        shortened = text
        while shortened and font.size(shortened + "...")[0] > max_width:
            shortened = shortened[:-1]
        self._text(screen, shortened + "...", pos, color, font)

    def _text(
        self,
        screen: pygame.Surface,
        text: str,
        pos: tuple[int, int],
        color: tuple[int, int, int],
        font: pygame.font.Font | None = None,
    ) -> None:
        surface = self._render_text(text, color, font or self.font)
        screen.blit(surface, pos)

    def _render_text(
        self,
        text: str,
        color: tuple[int, int, int],
        font: pygame.font.Font,
    ) -> pygame.Surface:
        key = (id(font), text, color)
        surface = self._text_cache.get(key)
        if surface is None:
            if len(self._text_cache) > 1_200:
                self._text_cache.clear()
            surface = font.render(text, True, color)
            self._text_cache[key] = surface
        return surface
