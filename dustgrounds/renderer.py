from __future__ import annotations

from pathlib import Path

import pygame

from .config import BACKGROUND, CELL_SIZE, GRID_MAJOR, GRID_MINOR
from .elements import ELEMENTS, ENERGY, GAS, LIQUID, POWDER, SOLID, WATER_LIKE, Element, color_for
from .sky import Sky

SKY_ASSET = Path(__file__).resolve().parent.parent / "assets" / "realistic-sky-clouds.png"


class Renderer:
    def __init__(self, world_width: int, world_height: int) -> None:
        self.world_width = world_width
        self.world_height = world_height
        self.cell_surface = pygame.Surface((world_width, world_height), pygame.SRCALPHA)
        self.scaled_surface: pygame.Surface | None = None
        self.scaled_size: tuple[int, int] | None = None
        self.grid_cache: dict[tuple[int, int], pygame.Surface] = {}
        self.color_cache: dict[tuple[Element, int, int, int, int], int] = {}
        self.block_surface_cache: dict[int, tuple[int, tuple[int, int], pygame.Surface]] = {}
        self.sky = Sky()
        self.sky_image = self._load_sky_image()
        self.sky_cache: dict[tuple[int, int], pygame.Surface] = {}

    def draw(self, screen: pygame.Surface, world) -> None:
        size = screen.get_size()
        self._draw_sky(screen, world, size)
        self._draw_particles(screen, world, size)
        self._draw_material_glow(screen, world, size)
        self._draw_blocks(screen, world, size)

    def draw_brush(
        self,
        screen: pygame.Surface,
        mouse_pos: tuple[int, int],
        brush_radius: int,
        selected: Element,
        tool_mode: str = "spawn",
    ) -> None:
        scale_x = screen.get_width() / self.world_width
        scale_y = screen.get_height() / self.world_height
        radius = max(5, round(brush_radius * min(scale_x, scale_y)))
        if tool_mode == "vacuum":
            vacuum_radius = max(14, radius * 2)
            pygame.draw.circle(screen, (76, 202, 236, 70), mouse_pos, vacuum_radius, width=1)
            pygame.draw.circle(screen, (235, 246, 248), mouse_pos, max(5, radius // 2), width=1)
            for offset in (-9, 0, 9):
                pygame.draw.line(
                    screen,
                    (126, 217, 239),
                    (mouse_pos[0] - vacuum_radius + 6, mouse_pos[1] + offset),
                    (mouse_pos[0] - 7, mouse_pos[1] + offset // 3),
                    1,
                )
            return

        color = ELEMENTS[selected].swatch if selected in ELEMENTS else (230, 230, 230)
        pygame.draw.circle(screen, (*color, 80), mouse_pos, radius, width=1)
        pygame.draw.circle(screen, (235, 238, 236), mouse_pos, radius, width=1)

    def _load_sky_image(self) -> pygame.Surface | None:
        if not SKY_ASSET.exists():
            return None
        try:
            return pygame.image.load(str(SKY_ASSET)).convert()
        except pygame.error:
            return None

    def _draw_sky(self, screen: pygame.Surface, world, size: tuple[int, int]) -> None:
        # Primary renderer: procedural Sky object
        try:
            self.sky.render(screen, world, size)
            return
        except Exception:
            # Fallback to image or gradient if Sky fails
            pass

        if self.sky_image is None:
            self._draw_fallback_sky(screen, size)
            return

        cached = self.sky_cache.get(size)
        if cached is None:
            image = self.sky_image
            scale = max(size[0] / image.get_width(), size[1] / image.get_height())
            scaled_size = (max(1, round(image.get_width() * scale)), max(1, round(image.get_height() * scale)))
            scaled = pygame.transform.smoothscale(image, scaled_size)
            crop = pygame.Rect(
                max(0, (scaled_size[0] - size[0]) // 2),
                max(0, (scaled_size[1] - size[1]) // 2),
                size[0],
                size[1],
            )
            cached = pygame.Surface(size)
            cached.blit(scaled, (0, 0), crop)
            self.sky_cache[size] = cached
            if len(self.sky_cache) > 6:
                oldest = next(iter(self.sky_cache))
                if oldest != size:
                    self.sky_cache.pop(oldest, None)
        screen.blit(cached, (0, 0))

    def _draw_fallback_sky(self, screen: pygame.Surface, size: tuple[int, int]) -> None:
        width, height = size
        if width <= 0 or height <= 0:
            return
        for y in range(height):
            t = y / max(1, height - 1)
            color = (
                round(39 + 117 * t),
                round(112 + 100 * t),
                round(194 + 48 * t),
            )
            pygame.draw.line(screen, color, (0, y), (width, y))
        pygame.draw.circle(screen, (255, 255, 255, 68), (round(width * 0.18), round(height * 0.22)), max(35, round(width * 0.11)))

    def _draw_grid(self, screen: pygame.Surface, size: tuple[int, int]) -> None:
        grid = self.grid_cache.get(size)
        if grid is None:
            grid = pygame.Surface(size, pygame.SRCALPHA)
            minor = CELL_SIZE * 4
            major = CELL_SIZE * 10
            for x in range(0, size[0], minor):
                pygame.draw.line(grid, (*GRID_MINOR, 118), (x, 0), (x, size[1]))
            for y in range(0, size[1], minor):
                pygame.draw.line(grid, (*GRID_MINOR, 118), (0, y), (size[0], y))
            for x in range(0, size[0], major):
                pygame.draw.line(grid, (*GRID_MAJOR, 165), (x, 0), (x, size[1]), 1)
            for y in range(0, size[1], major):
                pygame.draw.line(grid, (*GRID_MAJOR, 165), (0, y), (size[0], y), 1)
            self.grid_cache[size] = grid
        screen.blit(grid, (0, 0))

    def _draw_particles(self, screen: pygame.Surface, world, size: tuple[int, int]) -> None:
        self.cell_surface.fill((0, 0, 0, 0))
        pixels = pygame.PixelArray(self.cell_surface)
        map_rgb = self.cell_surface.map_rgb
        for index in world.occupied:
            element = world.cells[index]
            if element == Element.EMPTY:
                continue
            x = index % world.width
            y = index // world.width
            pixels[x, y] = self._mapped_color(world, index, element, map_rgb)
        del pixels

        if self.scaled_size != size or self.scaled_surface is None:
            self.scaled_size = size
            self.scaled_surface = pygame.Surface(size, pygame.SRCALPHA)
        pygame.transform.scale(self.cell_surface, size, self.scaled_surface)
        screen.blit(self.scaled_surface, (0, 0))

    def _draw_material_glow(self, screen: pygame.Surface, world, size: tuple[int, int]) -> None:
        scale_x = size[0] / world.width
        scale_y = size[1] / world.height
        glow = None
        for index in world.occupied:
            x = index % world.width
            y = index // world.width
            if (x & 1) or (y & 1):
                continue
            element = world.cells[index]
            if element == Element.EMPTY:
                continue
            info = ELEMENTS[element]
            if element == Element.FIRE:
                if (world.variants[index] + world.tick + x * 7 + y * 11) % 3 != 0:
                    continue
                if glow is None:
                    glow = pygame.Surface(size, pygame.SRCALPHA)
                self._draw_fire_wisp(glow, x, y, scale_x, scale_y, world.heat[index], world.variants[index], world.tick)
                continue
            if element == Element.SPARK:
                if (world.variants[index] + world.tick + x * 3 + y * 5) % 4 != 0:
                    continue
                if glow is None:
                    glow = pygame.Surface(size, pygame.SRCALPHA)
                self._draw_spark_streak(glow, x, y, scale_x, scale_y, world.variants[index], world.tick)
                continue
            if info.glow is None:
                continue
            if (world.variants[index] + world.tick + x * 3 + y * 5) % 13 != 0:
                continue
            if glow is None:
                glow = pygame.Surface(size, pygame.SRCALPHA)
            alpha = 32 + world.heat[index] // 12
            radius = 9 + world.heat[index] // 42
            color = info.glow
            pygame.draw.circle(
                glow,
                (*color, min(84, alpha)),
                (round(x * scale_x), round(y * scale_y)),
                radius,
            )
        if glow is not None:
            screen.blit(glow, (0, 0), special_flags=pygame.BLEND_ADD)

    def _draw_fire_wisp(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        scale_x: float,
        scale_y: float,
        heat: int,
        variant: int,
        tick: int,
    ) -> None:
        phase = (variant * 17 + tick * 5 + x * 13 + y * 3) & 31
        lean = round(((phase / 31) - 0.5) * max(3, scale_x * 1.7))
        base_x = round((x + 0.5) * scale_x)
        base_y = round((y + 1.0) * scale_y)
        height = max(7, round(scale_y * (1.8 + heat / 95) + (phase % 5)))
        half_width = max(2, round(scale_x * (0.55 + (phase % 4) * 0.08)))
        mid_y = base_y - round(height * 0.55)
        tip_y = base_y - height
        tip_x = base_x + lean

        outer = (
            (base_x - half_width, base_y),
            (base_x + half_width, base_y),
            (tip_x + max(1, half_width // 2), mid_y),
            (tip_x, tip_y),
            (tip_x - max(1, half_width // 2), mid_y),
        )
        pygame.draw.polygon(surface, (255, 74, 18, 82), outer)

        inner_height = max(4, round(height * 0.68))
        inner_width = max(1, half_width // 2)
        inner_tip_y = base_y - inner_height
        inner_tip_x = base_x + round(lean * 0.55)
        inner = (
            (base_x - inner_width, base_y),
            (base_x + inner_width, base_y),
            (inner_tip_x + 1, base_y - round(inner_height * 0.5)),
            (inner_tip_x, inner_tip_y),
            (inner_tip_x - 1, base_y - round(inner_height * 0.5)),
        )
        pygame.draw.polygon(surface, (255, 188, 42, 112), inner)
        if heat > 210 or phase % 6 == 0:
            core_tip = (base_x + round(lean * 0.3), base_y - round(inner_height * 0.62))
            pygame.draw.line(surface, (255, 247, 168, 128), (base_x, base_y), core_tip, max(1, round(scale_x * 0.35)))

    def _draw_spark_streak(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        scale_x: float,
        scale_y: float,
        variant: int,
        tick: int,
    ) -> None:
        phase = (variant * 19 + tick * 7 + x * 5 + y * 9) & 15
        start = (round((x + 0.5) * scale_x), round((y + 0.5) * scale_y))
        end = (start[0] + (phase % 5) - 2, start[1] - max(4, round(scale_y * 1.5)))
        pygame.draw.line(surface, (255, 230, 104, 132), start, end, max(1, round(scale_x * 0.35)))

    def _draw_blocks(self, screen: pygame.Surface, world, size: tuple[int, int]) -> None:
        blocks = getattr(world, "blocks", None)
        if not blocks:
            return
        scale_x = size[0] / world.width
        scale_y = size[1] / world.height
        for block in world.blocks:
            rect = pygame.Rect(
                round(block.x * scale_x),
                round(block.y * scale_y),
                max(1, round(block.width * scale_x)),
                max(1, round(block.height * scale_y)),
            )
            block_surface = self._block_surface(block)
            scaled = pygame.transform.scale(block_surface, rect.size)
            screen.blit(scaled, rect)
            pygame.draw.rect(screen, (93, 101, 101), rect, width=1, border_radius=1)
            pygame.draw.line(screen, (135, 144, 142), (rect.x + 2, rect.y + 2), (rect.right - 3, rect.y + 2), 1)
            pygame.draw.line(screen, (21, 23, 23), (rect.x + 2, rect.bottom - 3), (rect.right - 3, rect.bottom - 3), 1)
            if block.dragging:
                pygame.draw.rect(screen, (0, 165, 214), rect.inflate(2, 2), width=1, border_radius=3)

    def _block_surface(self, block) -> pygame.Surface:
        key = id(block)
        size = (block.width, block.height)
        version = getattr(block, "damage_version", 0)
        cached = self.block_surface_cache.get(key)
        if cached is not None and cached[0] == version and cached[1] == size:
            return cached[2]
        if len(self.block_surface_cache) > 500:
            self.block_surface_cache.clear()

        surface = pygame.Surface(size, pygame.SRCALPHA)
        pixels = pygame.PixelArray(surface)
        map_rgb = surface.map_rgb
        material = getattr(block, "material", Element.CONCRETE)
        base = ELEMENTS[material].swatch if material in ELEMENTS else (127, 128, 120)
        destroyed = getattr(block, "destroyed", set())
        for y in range(block.height):
            for x in range(block.width):
                local = y * block.width + x
                if local in destroyed:
                    continue
                shade = ((x * 17 + y * 31 + local * 7) & 31) - 14
                edge_dark = 0
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < block.width and 0 <= ny < block.height and ny * block.width + nx in destroyed:
                        edge_dark = -35
                        break
                color = (
                    max(0, min(255, base[0] + shade + edge_dark)),
                    max(0, min(255, base[1] + shade + edge_dark)),
                    max(0, min(255, base[2] + shade + edge_dark)),
                    255,
                )
                pixels[x, y] = map_rgb(color)
        del pixels
        self.block_surface_cache[key] = (version, size, surface)
        return surface

    def _mapped_color(self, world, index: int, element: Element, map_rgb) -> int:
        variant = world.variants[index]
        moisture = world.moisture[index]
        heat = world.heat[index]
        info = ELEMENTS[element]
        if element == Element.SAND:
            tick_key = world.tick // 20
        elif element == Element.LAVA:
            tick_key = world.tick // 2
        elif info.state in (POWDER, SOLID):
            tick_key = world.tick // 9
        elif info.state == GAS:
            tick_key = world.tick // 3
        elif info.state == LIQUID and element not in WATER_LIKE:
            tick_key = world.tick // 5
        elif info.state == ENERGY:
            tick_key = world.tick
        else:
            tick_key = world.tick

        key = (element, variant, moisture >> 3, heat >> 3, tick_key)
        cached = self.color_cache.get(key)
        if cached is not None:
            return cached
        if len(self.color_cache) > 80_000:
            self.color_cache.clear()
        color = color_for(element, variant, moisture, heat, world.tick)
        mapped = map_rgb((*color, 255))
        self.color_cache[key] = mapped
        return mapped
