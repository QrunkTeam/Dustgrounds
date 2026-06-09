from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .config import CELL_SIZE, GRID_HEIGHT, GRID_WIDTH
from .elements import ELEMENTS, ENERGY_ELEMENTS, GASES, LIQUIDS, POWDERS, SOLIDS, Element
from .physics import update_world


DEFAULT_BLOCK_WIDTH = 20
DEFAULT_BLOCK_HEIGHT = 14
MIN_BLOCK_SIZE = 1
BLOCK_GRAVITY = 0.22
BLOCK_MAX_SPEED = 7.5
IDLE_WAKE_CHECKS = 6_000
IDLE_WAKE_LIMIT = 700
DEFAULT_MAP_SEED = 72_041


@dataclass
class PhysicsBlock:
    x: float
    y: float
    width: int = DEFAULT_BLOCK_WIDTH
    height: int = DEFAULT_BLOCK_HEIGHT
    vx: float = 0.0
    vy: float = 0.0
    dragging: bool = False
    grab_x: float = 0.0
    grab_y: float = 0.0
    material: Element = Element.CONCRETE
    destroyed: set[int] = field(default_factory=set)
    damage_version: int = 0

    def local_index(self, x: int, y: int) -> int:
        return y * self.width + x

    def has_solid_cell(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height and self.local_index(x, y) not in self.destroyed

    def remove_cell(self, x: int, y: int) -> bool:
        if not self.has_solid_cell(x, y):
            return False
        self.destroyed.add(self.local_index(x, y))
        self.damage_version += 1
        return True

    @property
    def solid_count(self) -> int:
        return self.width * self.height - len(self.destroyed)


@dataclass
class BlockDraft:
    start_x: int
    start_y: int
    end_x: int
    end_y: int


@dataclass
class ItemPhysicsResult:
    particles: int = 0
    displaced: int = 0
    removed: int = 0
    hard_particles: int = 0
    blocks: int = 0
    block_cells_removed: int = 0
    drag: float = 0.0

    @property
    def hit(self) -> bool:
        return self.particles > 0 or self.blocks > 0 or self.block_cells_removed > 0

    @property
    def hard_hit(self) -> bool:
        return self.hard_particles > 0 or self.blocks > 0 or self.block_cells_removed > 0

    def absorb(self, other: "ItemPhysicsResult") -> None:
        self.particles += other.particles
        self.displaced += other.displaced
        self.removed += other.removed
        self.hard_particles += other.hard_particles
        self.blocks += other.blocks
        self.block_cells_removed += other.block_cells_removed
        self.drag += other.drag


class World:
    def __init__(self, width: int = GRID_WIDTH, height: int = GRID_HEIGHT) -> None:
        self.width = width
        self.height = height
        self.size = width * height
        self.cells = [Element.EMPTY] * self.size
        self.variants = [0] * self.size
        self.moisture = [0] * self.size
        self.heat = [0] * self.size
        self.updated = [0] * self.size
        self.active: list[int] = []
        self.active_marks = [0] * self.size
        self.active_token = 1
        self.occupied: set[int] = set()
        self.blocks: list[PhysicsBlock] = []
        self.dragged_block: PhysicsBlock | None = None
        self.block_draft: BlockDraft | None = None
        self.tick = 1
        self.idle_scan_cursor = 0
        self.rng = random.Random()

    @classmethod
    def from_window_size(cls, width: int, height: int) -> "World":
        return cls(max(1, width // CELL_SIZE), max(1, height // CELL_SIZE))

    def index(self, x: int, y: int) -> int:
        return y * self.width + x

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def clear(self) -> None:
        self.cells[:] = [Element.EMPTY] * self.size
        self.variants[:] = [0] * self.size
        self.moisture[:] = [0] * self.size
        self.heat[:] = [0] * self.size
        self.active.clear()
        self._advance_active_token()
        self.occupied.clear()
        self.blocks.clear()
        self.dragged_block = None
        self.block_draft = None
        self.idle_scan_cursor = 0

    def reset_to_default_map(self) -> None:
        self.clear()
        self._build_grassland_map()

    def _build_grassland_map(self) -> None:
        rng = random.Random(DEFAULT_MAP_SEED + self.width * 1009 + self.height * 9173)
        base_surface = round(self.height * 0.72)
        rolling = max(3, round(self.height * 0.035))
        broad = max(4, round(self.height * 0.055))
        min_surface = self.height - 1

        for x in range(self.width):
            ridge = math.sin(x * 0.047 + 1.1) * rolling
            swell = math.sin(x * 0.017 + 2.4) * broad
            small = math.sin(x * 0.131 + 0.3) * 1.5
            surface_y = round(base_surface + ridge + swell + small)
            surface_y = max(round(self.height * 0.52), min(self.height - 18, surface_y))
            min_surface = min(min_surface, surface_y)

            for y in range(surface_y, self.height):
                depth = y - surface_y
                if depth <= 1:
                    element = Element.GRASS
                elif depth <= 4:
                    roll = rng.random()
                    element = Element.LOAM if roll < 0.28 else Element.DIRT
                elif depth <= 10:
                    roll = rng.random()
                    if roll < 0.12:
                        element = Element.CLAY
                    elif roll < 0.24:
                        element = Element.SILT
                    else:
                        element = Element.DIRT
                elif depth <= 17:
                    roll = rng.random()
                    if roll < 0.22:
                        element = Element.GRAVEL
                    elif roll < 0.32:
                        element = Element.SANDSTONE
                    else:
                        element = Element.DIRT
                else:
                    roll = rng.random()
                    if roll < 0.08:
                        element = Element.BASALT
                    elif roll < 0.18:
                        element = Element.GRANITE
                    else:
                        element = Element.STONE
                self._set_map_cell(x, y, element, rng)

        self.wake_area(0, max(0, min_surface - 3), self.width, self.height)

    def _set_map_cell(self, x: int, y: int, element: Element, rng: random.Random) -> None:
        if not self.in_bounds(x, y):
            return
        index = self.index(x, y)
        self.cells[index] = element
        self.variants[index] = rng.randrange(256)
        self.moisture[index] = 0
        self.heat[index] = ELEMENTS[element].initial_heat if element in ELEMENTS else 0
        self.occupied.add(index)

    def clear_liquids(self) -> None:
        for index in tuple(self.occupied):
            cell = self.cells[index]
            if cell in LIQUIDS:
                self.set_cell_index(index, Element.EMPTY)

    def clear_solids(self) -> None:
        for index in tuple(self.occupied):
            cell = self.cells[index]
            if cell in SOLIDS or cell in POWDERS:
                self.set_cell_index(index, Element.EMPTY)

    def set_cell(self, x: int, y: int, element: Element) -> None:
        if self.in_bounds(x, y):
            self.set_cell_index(self.index(x, y), element)

    def set_cell_index(self, index: int, element: Element) -> None:
        if element != Element.EMPTY and self.is_block_index(index):
            return
        old = self.cells[index]
        self.cells[index] = element
        self.variants[index] = self.rng.randrange(256)
        self.moisture[index] = 0
        self.heat[index] = ELEMENTS[element].initial_heat if element in ELEMENTS else 0
        if old != Element.EMPTY and element == Element.EMPTY:
            self.occupied.discard(index)
        elif element != Element.EMPTY:
            self.occupied.add(index)
        self.activate_around_index(index)

    def swap(self, index_a: int, index_b: int) -> None:
        self.cells[index_a], self.cells[index_b] = self.cells[index_b], self.cells[index_a]
        self.variants[index_a], self.variants[index_b] = self.variants[index_b], self.variants[index_a]
        self.moisture[index_a], self.moisture[index_b] = self.moisture[index_b], self.moisture[index_a]
        self.heat[index_a], self.heat[index_b] = self.heat[index_b], self.heat[index_a]
        if self.cells[index_a] == Element.EMPTY:
            self.occupied.discard(index_a)
        else:
            self.occupied.add(index_a)
        if self.cells[index_b] == Element.EMPTY:
            self.occupied.discard(index_b)
        else:
            self.occupied.add(index_b)
        self.updated[index_a] = self.tick
        self.updated[index_b] = self.tick
        self.activate_around_index(index_a)
        self.activate_around_index(index_b)

    def move(self, source: int, target: int) -> None:
        self.cells[target] = self.cells[source]
        self.variants[target] = self.variants[source]
        self.moisture[target] = self.moisture[source]
        self.heat[target] = self.heat[source]
        self.cells[source] = Element.EMPTY
        self.variants[source] = 0
        self.moisture[source] = 0
        self.heat[source] = 0
        self.occupied.discard(source)
        self.occupied.add(target)
        self.updated[source] = self.tick
        self.updated[target] = self.tick
        self.activate_around_index(source)
        self.activate_around_index(target)

    def take_active(self) -> list[int]:
        active = self.active
        self.active = []
        self._advance_active_token()
        return active

    def _advance_active_token(self) -> None:
        self.active_token += 1
        if self.active_token > 1_000_000:
            self.active_token = 1
            self.active_marks[:] = [0] * self.size

    def activate_around_index(self, index: int) -> None:
        x = index % self.width
        y = index // self.width
        cells = self.cells
        active = self.active
        marks = self.active_marks
        token = self.active_token
        width = self.width
        height = self.height
        for dy in (-1, 0, 1):
            ny = y + dy
            if ny < 0 or ny >= height:
                continue
            row = ny * width
            for dx in (-1, 0, 1):
                nx = x + dx
                if 0 <= nx < width:
                    neighbor = row + nx
                    if cells[neighbor] != Element.EMPTY and marks[neighbor] != token:
                        marks[neighbor] = token
                        active.append(neighbor)

    def keep_active(self, index: int) -> None:
        if 0 <= index < self.size and self.cells[index] != Element.EMPTY and self.active_marks[index] != self.active_token:
            self.active_marks[index] = self.active_token
            self.active.append(index)

    def wake_area(self, left: int, top: int, right: int, bottom: int) -> None:
        left = max(0, left)
        top = max(0, top)
        right = min(self.width, right)
        bottom = min(self.height, bottom)
        if left >= right or top >= bottom:
            return
        for y in range(top, bottom):
            row = y * self.width
            for x in range(left, right):
                self.keep_active(row + x)

    def paint_at_pixel(
        self,
        pos: tuple[int, int],
        element: Element,
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        cell_x, cell_y = self.pixel_to_cell(pos, window_size)
        self.paint_cells(cell_x, cell_y, radius, element)

    def erase_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        cell_x, cell_y = self.pixel_to_cell(pos, window_size)
        self.paint_cells(cell_x, cell_y, radius, Element.EMPTY)

    def pixel_to_cell(self, pos: tuple[int, int], window_size: tuple[int, int]) -> tuple[int, int]:
        scale_x = window_size[0] / self.width
        scale_y = window_size[1] / self.height
        return int(pos[0] / scale_x), int(pos[1] / scale_y)

    def pixel_to_cell_float(self, pos: tuple[float, float], window_size: tuple[int, int]) -> tuple[float, float]:
        scale_x = window_size[0] / self.width
        scale_y = window_size[1] / self.height
        return pos[0] / scale_x, pos[1] / scale_y

    def screen_radius_to_cells(self, radius: float, window_size: tuple[int, int]) -> int:
        scale_x = window_size[0] / self.width
        scale_y = window_size[1] / self.height
        return max(1, math.ceil(radius / max(0.001, min(scale_x, scale_y))))

    def paint_cells(self, center_x: int, center_y: int, radius: int, element: Element) -> None:
        radius_sq = radius * radius
        density = ELEMENTS[element].brush_density if element in ELEMENTS else 1.0
        for y in range(center_y - radius, center_y + radius + 1):
            for x in range(center_x - radius, center_x + radius + 1):
                if not self.in_bounds(x, y):
                    continue
                dx = x - center_x
                dy = y - center_y
                if dx * dx + dy * dy > radius_sq:
                    continue
                if element != Element.EMPTY and self.rng.random() > density:
                    continue
                index = self.index(x, y)
                self.set_cell_index(index, element)

    def vacuum_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        center_x, center_y = self.pixel_to_cell(pos, window_size)
        radius = max(4, radius)
        radius_sq = radius * radius
        candidates: list[tuple[int, int, int]] = []
        for y in range(center_y - radius, center_y + radius + 1):
            for x in range(center_x - radius, center_x + radius + 1):
                if not self.in_bounds(x, y) or self.is_block_cell(x, y):
                    continue
                dx = center_x - x
                dy = center_y - y
                distance_sq = dx * dx + dy * dy
                if distance_sq <= radius_sq:
                    index = self.index(x, y)
                    if self.cells[index] != Element.EMPTY:
                        candidates.append((distance_sq, x, y))

        candidates.sort()
        for distance_sq, x, y in candidates:
            index = self.index(x, y)
            if self.cells[index] == Element.EMPTY:
                continue
            if distance_sq <= 2:
                self.set_cell_index(index, Element.EMPTY)
                continue

            step_x = 0 if center_x == x else (1 if center_x > x else -1)
            step_y = 0 if center_y == y else (1 if center_y > y else -1)
            targets = (
                (x + step_x, y + step_y),
                (x + step_x, y),
                (x, y + step_y),
            )
            for target_x, target_y in targets:
                if not self.in_bounds(target_x, target_y) or self.is_block_cell(target_x, target_y):
                    continue
                target = self.index(target_x, target_y)
                if self.cells[target] == Element.EMPTY:
                    self.move(index, target)
                    break
            else:
                self.keep_active(index)

    def extinguisher_spray_at_pixels(
        self,
        origin_pos: tuple[int, int],
        target_pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        origin_x, origin_y = self.pixel_to_cell_float(origin_pos, window_size)
        target_x, target_y = self.pixel_to_cell_float(target_pos, window_size)
        direction_x = target_x - origin_x
        direction_y = target_y - origin_y
        length = math.hypot(direction_x, direction_y)
        if length < 0.1:
            return

        direction_x /= length
        direction_y /= length
        spray_length = max(6.0, min(length, 42.0))
        spray_radius = max(3.0, min(14.0, radius * 1.15))
        left = math.floor(min(origin_x, origin_x + direction_x * spray_length) - spray_radius - 3)
        right = math.ceil(max(origin_x, origin_x + direction_x * spray_length) + spray_radius + 3)
        top = math.floor(min(origin_y, origin_y + direction_y * spray_length) - spray_radius - 3)
        bottom = math.ceil(max(origin_y, origin_y + direction_y * spray_length) + spray_radius + 3)

        for y in range(max(0, top), min(self.height, bottom + 1)):
            for x in range(max(0, left), min(self.width, right + 1)):
                if self.is_block_cell(x, y):
                    continue
                offset_x = x + 0.5 - origin_x
                offset_y = y + 0.5 - origin_y
                along = offset_x * direction_x + offset_y * direction_y
                if along < 0.7 or along > spray_length + 1.5:
                    continue
                t = along / spray_length
                perpendicular_x = offset_x - direction_x * along
                perpendicular_y = offset_y - direction_y * along
                half_width = 1.2 + spray_radius * (0.16 + t * 0.84)
                distance = math.hypot(perpendicular_x, perpendicular_y)
                if distance > half_width:
                    continue

                edge_falloff = 1.0 - distance / max(0.001, half_width)
                range_falloff = 1.05 - t * 0.34
                strength = max(0.0, min(1.0, edge_falloff * range_falloff))
                if strength <= 0:
                    continue

                index = self.index(x, y)
                element = self.cells[index]
                if element in (Element.FIRE, Element.SPARK):
                    roll = self.rng.random()
                    if roll < 0.42 + strength * 0.58:
                        replacement = Element.CARBON_DIOXIDE if self.rng.random() < 0.58 else (Element.SMOKE if element == Element.FIRE else Element.EMPTY)
                        self.set_cell_index(index, replacement)
                        self.heat[index] = 34 if replacement == Element.SMOKE else 0
                    else:
                        self.heat[index] = max(0, self.heat[index] - round(150 * strength))
                        self.keep_active(index)
                    continue

                if element != Element.EMPTY:
                    if self.heat[index] > 0:
                        self.heat[index] = max(0, self.heat[index] - round(105 * strength))
                    if element == Element.OXYGEN and self.rng.random() < 0.34 * strength:
                        self.set_cell_index(index, Element.CARBON_DIOXIDE)
                    elif element in GASES and element != Element.CARBON_DIOXIDE and self.rng.random() < 0.14 * strength:
                        self.set_cell_index(index, Element.CARBON_DIOXIDE)
                    else:
                        self.keep_active(index)
                    continue

                if self.rng.random() < 0.06 + 0.24 * strength:
                    self.set_cell_index(index, Element.CARBON_DIOXIDE)
                    self.heat[index] = 0

        self.wake_area(left, top, right + 1, bottom + 1)

    def damage_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        center_x, center_y = self.pixel_to_cell(pos, window_size)
        self._damage_blocks(center_x, center_y, max(1, radius), explosive=False)

    def item_contact_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
        *,
        hard_only: bool = True,
        include_powders: bool = False,
    ) -> bool:
        center_x, center_y = self.pixel_to_cell(pos, window_size)
        return self._item_contact_at_cell(center_x, center_y, max(1, radius), hard_only, include_powders)

    def granular_support_at_pixel(self, pos: tuple[int, int], window_size: tuple[int, int]) -> bool:
        cell_x, cell_y = self.pixel_to_cell(pos, window_size)
        if not self.in_bounds(cell_x, cell_y):
            return False
        element = self.cells[self.index(cell_x, cell_y)]
        return element in POWDERS

    def apply_item_physics_at_pixel(
        self,
        pos: tuple[int, int],
        velocity: tuple[float, float],
        radius: int,
        window_size: tuple[int, int],
        item_element: Element,
        *,
        previous_pos: tuple[int, int] | None = None,
        damage_blocks: bool = True,
        damage_scale: float = 1.0,
    ) -> ItemPhysicsResult:
        return self.apply_item_segment_physics_at_pixel(
            pos,
            pos,
            velocity,
            radius,
            window_size,
            item_element,
            previous_start=previous_pos,
            previous_end=previous_pos,
            damage_blocks=damage_blocks,
            damage_scale=damage_scale,
        )

    def apply_item_segment_physics_at_pixel(
        self,
        start: tuple[int, int],
        end: tuple[int, int],
        velocity: tuple[float, float],
        radius: int,
        window_size: tuple[int, int],
        item_element: Element,
        *,
        previous_start: tuple[int, int] | None = None,
        previous_end: tuple[int, int] | None = None,
        damage_blocks: bool = True,
        damage_scale: float = 1.0,
    ) -> ItemPhysicsResult:
        radius = max(1, radius)
        previous_start = start if previous_start is None else previous_start
        previous_end = end if previous_end is None else previous_end

        start_cell = self.pixel_to_cell_float(start, window_size)
        end_cell = self.pixel_to_cell_float(end, window_size)
        previous_start_cell = self.pixel_to_cell_float(previous_start, window_size)
        previous_end_cell = self.pixel_to_cell_float(previous_end, window_size)

        scale_x = window_size[0] / self.width
        scale_y = window_size[1] / self.height
        velocity_cells = (velocity[0] / scale_x, velocity[1] / scale_y)
        velocity_length = math.hypot(*velocity_cells)
        if velocity_length > 0:
            direction = (velocity_cells[0] / velocity_length, velocity_cells[1] / velocity_length)
        else:
            direction = (0.0, -1.0)

        item_info = ELEMENTS.get(item_element)
        item_density = item_info.density if item_info is not None else 1200
        speed = math.hypot(*velocity)
        mass_scale = max(0.18, min(3.6, math.sqrt(max(1, item_density) / 2600)))
        speed_scale = max(0.18, min(6.0, speed / 320))
        base_strength = max(0.12, damage_scale * mass_scale * speed_scale)

        span = math.hypot(end_cell[0] - start_cell[0], end_cell[1] - start_cell[1])
        span_steps = max(1, min(24, math.ceil(span / max(1.0, radius * 0.8))))
        start_motion = math.hypot(start_cell[0] - previous_start_cell[0], start_cell[1] - previous_start_cell[1])
        end_motion = math.hypot(end_cell[0] - previous_end_cell[0], end_cell[1] - previous_end_cell[1])
        motion_steps = max(1, min(10, math.ceil(max(start_motion, end_motion) / max(1.0, radius * 0.75))))

        touched_particles: set[int] = set()
        sampled_centers: set[tuple[int, int]] = set()
        damaged_centers: set[tuple[int, int]] = set()
        result = ItemPhysicsResult()
        for motion_step in range(motion_steps + 1):
            motion_t = motion_step / motion_steps
            swept_start = (
                previous_start_cell[0] + (start_cell[0] - previous_start_cell[0]) * motion_t,
                previous_start_cell[1] + (start_cell[1] - previous_start_cell[1]) * motion_t,
            )
            swept_end = (
                previous_end_cell[0] + (end_cell[0] - previous_end_cell[0]) * motion_t,
                previous_end_cell[1] + (end_cell[1] - previous_end_cell[1]) * motion_t,
            )
            for span_step in range(span_steps + 1):
                span_t = span_step / span_steps
                center_x = round(swept_start[0] + (swept_end[0] - swept_start[0]) * span_t)
                center_y = round(swept_start[1] + (swept_end[1] - swept_start[1]) * span_t)
                if not self.in_bounds(center_x, center_y):
                    continue
                center_key = (center_x, center_y)
                if center_key in sampled_centers:
                    continue
                sampled_centers.add(center_key)
                result.absorb(
                    self._apply_item_collider_at_cell(
                        center_x,
                        center_y,
                        radius,
                        direction,
                        velocity,
                        item_element,
                        item_density,
                        base_strength,
                        damage_blocks,
                        damage_scale,
                        touched_particles,
                        damaged_centers,
                    )
                )
        result.drag = min(12.0, result.drag)
        return result

    def hammer_strike_at_pixel(
        self,
        pos: tuple[int, int],
        velocity: tuple[float, float],
        radius: int,
        window_size: tuple[int, int],
    ) -> bool:
        speed = math.hypot(*velocity)
        if speed < 120:
            return False

        strike_radius = max(2, min(9, radius + round(speed / 900)))
        damage_scale = max(0.7, min(2.4, speed / 760))
        result = self.apply_item_physics_at_pixel(
            pos,
            velocity,
            strike_radius + 1,
            window_size,
            Element.SLEDGE_HAMMER,
            damage_blocks=True,
            damage_scale=damage_scale,
        )
        return result.hard_hit

    def block_contact_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> bool:
        center_x, center_y = self.pixel_to_cell(pos, window_size)
        radius = max(1, radius)
        radius_sq = radius * radius
        for y in range(max(0, center_y - radius), min(self.height, center_y + radius + 1)):
            for x in range(max(0, center_x - radius), min(self.width, center_x + radius + 1)):
                dx = x - center_x
                dy = y - center_y
                if dx * dx + dy * dy <= radius_sq and self.is_block_cell(x, y):
                    return True
        return False

    def _item_contact_at_cell(
        self,
        center_x: int,
        center_y: int,
        radius: int,
        hard_only: bool,
        include_powders: bool,
    ) -> bool:
        radius_sq = radius * radius
        for y in range(max(0, center_y - radius), min(self.height, center_y + radius + 1)):
            for x in range(max(0, center_x - radius), min(self.width, center_x + radius + 1)):
                dx = x - center_x
                dy = y - center_y
                if dx * dx + dy * dy > radius_sq:
                    continue
                if self.is_block_cell(x, y):
                    return True
                if not hard_only:
                    if self.cells[self.index(x, y)] != Element.EMPTY:
                        return True
                    continue
                element = self.cells[self.index(x, y)]
                if element in SOLIDS or (include_powders and element in POWDERS):
                    return True
        return False

    def _apply_item_collider_at_cell(
        self,
        center_x: int,
        center_y: int,
        radius: int,
        direction: tuple[float, float],
        velocity: tuple[float, float],
        item_element: Element,
        item_density: int,
        base_strength: float,
        damage_blocks: bool,
        damage_scale: float,
        touched_particles: set[int],
        damaged_centers: set[tuple[int, int]],
    ) -> ItemPhysicsResult:
        result = ItemPhysicsResult()
        radius_sq = radius * radius
        saw_block = False
        for y in range(max(0, center_y - radius), min(self.height, center_y + radius + 1)):
            for x in range(max(0, center_x - radius), min(self.width, center_x + radius + 1)):
                dx = x - center_x
                dy = y - center_y
                distance_sq = dx * dx + dy * dy
                if distance_sq > radius_sq:
                    continue
                if self.is_block_cell(x, y):
                    saw_block = True
                    result.blocks += 1
                    continue

                index = self.index(x, y)
                element = self.cells[index]
                if element == Element.EMPTY or index in touched_particles:
                    continue
                touched_particles.add(index)

                result.particles += 1
                if element in SOLIDS:
                    result.hard_particles += 1

                info = ELEMENTS[element]
                distance = max(1.0, math.sqrt(distance_sq))
                falloff = 1.0 - distance_sq / max(1, radius_sq)
                density_ratio = item_density / max(1, item_density + info.density)
                state_scale = self._item_particle_state_scale(element)
                strength = max(0.08, base_strength * (0.38 + density_ratio) * state_scale * (0.2 + falloff * 0.8))
                radial_x = dx / distance
                radial_y = dy / distance
                impulse_x = direction[0] * 0.78 + radial_x * 0.32
                impulse_y = direction[1] * 0.78 + radial_y * 0.32
                if abs(impulse_x) + abs(impulse_y) < 0.01:
                    impulse_x, impulse_y = radial_x, radial_y

                moved = self._push_cell_from_item(index, x, y, impulse_x, impulse_y, strength, element)
                if moved:
                    result.displaced += 1
                elif self._crush_particle_from_item(index, element, strength, item_element):
                    result.removed += 1
                else:
                    self.keep_active(index)
                result.drag += min(1.8, strength * (0.15 if element in GASES else 0.36 if element in LIQUIDS else 0.62))

        if saw_block and damage_blocks and base_strength > 0.28:
            damage_key = (center_x // 2, center_y // 2)
            if damage_key not in damaged_centers:
                damaged_centers.add(damage_key)
                removed = self._damage_blocks(
                    center_x,
                    center_y,
                    radius,
                    explosive=False,
                    force=velocity,
                    damage_scale=max(0.18, damage_scale),
                )
                result.block_cells_removed += removed
        return result

    def _item_particle_state_scale(self, element: Element) -> float:
        if element in GASES:
            return 0.34
        if element in LIQUIDS:
            return 0.72
        if element in POWDERS:
            return 1.0
        if element in ENERGY_ELEMENTS:
            return 0.42
        if element in SOLIDS:
            return 0.82
        return 0.55

    def _push_cell_from_item(
        self,
        index: int,
        x: int,
        y: int,
        impulse_x: float,
        impulse_y: float,
        strength: float,
        element: Element,
    ) -> bool:
        if self.cells[index] != element:
            return False

        length = max(0.001, math.hypot(impulse_x, impulse_y))
        direction_x = impulse_x / length
        direction_y = impulse_y / length
        tangent_x = -direction_y
        tangent_y = direction_x
        push = max(1, min(10, round(strength * 3.3)))
        side_order = (0, self.rng.choice((-1, 1)), self.rng.choice((-2, 2)), -1, 1)
        for distance in range(push, 0, -1):
            for side in side_order:
                target_x = round(x + direction_x * distance + tangent_x * side)
                target_y = round(y + direction_y * distance + tangent_y * side)
                if target_x == x and target_y == y:
                    continue
                target = self._item_displacement_target(target_x, target_y, element)
                if target is None:
                    continue
                if self.cells[target] == Element.EMPTY:
                    self.move(index, target)
                else:
                    self.swap(index, target)
                return True
        return False

    def _item_displacement_target(self, x: int, y: int, element: Element) -> int | None:
        if not self.in_bounds(x, y) or self.is_block_cell(x, y):
            return None
        target = self.index(x, y)
        other = self.cells[target]
        if other == Element.EMPTY:
            return target
        if other in GASES and element not in GASES:
            return target
        if other in LIQUIDS and element in (SOLIDS | POWDERS) and ELEMENTS[element].density > ELEMENTS[other].density + 120:
            return target
        return None

    def _crush_particle_from_item(self, index: int, element: Element, strength: float, item_element: Element) -> bool:
        if element in ENERGY_ELEMENTS and strength > 0.55:
            if element == Element.FIRE and self.rng.random() < 0.45:
                self.set_cell_index(index, Element.SMOKE)
            else:
                self.set_cell_index(index, Element.EMPTY)
            return True
        if element in GASES and strength > 1.35 and self.rng.random() < min(0.55, strength / 4):
            self.set_cell_index(index, Element.EMPTY)
            return True
        if element in LIQUIDS and strength > 2.6 and self.rng.random() < 0.12:
            self.set_cell_index(index, Element.EMPTY)
            return True
        if element in POWDERS and strength > 3.4 and item_element == Element.SLEDGE_HAMMER and self.rng.random() < 0.06:
            self.set_cell_index(index, Element.GRAVEL if self.rng.random() < 0.35 else Element.EMPTY)
            return True
        return False

    def explode_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        center_x, center_y = self.pixel_to_cell(pos, window_size)
        radius = max(3, radius)
        self._damage_blocks(center_x, center_y, radius, explosive=True)
        self._blast_particles(center_x, center_y, radius)

    def grenade_explosion_at_pixel(
        self,
        pos: tuple[int, int],
        radius: int,
        window_size: tuple[int, int],
    ) -> None:
        center_x, center_y = self.pixel_to_cell(pos, window_size)
        radius = max(7, radius)
        self._damage_blocks(center_x, center_y, radius, explosive=True)
        self._blast_particles(center_x, center_y, radius)
        self._spawn_grenade_blast_particles(center_x, center_y, radius)
        self.wake_area(center_x - radius - 4, center_y - radius - 4, center_x + radius + 5, center_y + radius + 5)

    def _damage_blocks(
        self,
        center_x: int,
        center_y: int,
        radius: int,
        *,
        explosive: bool,
        force: tuple[float, float] = (0.0, 0.0),
        damage_scale: float = 1.0,
    ) -> int:
        radius_sq = radius * radius
        total_removed = 0
        force_x, force_y = force
        force_length = math.hypot(force_x, force_y)
        for block in tuple(self.blocks):
            left, top, right, bottom = self._block_bounds(block)
            min_x = max(left, center_x - radius)
            max_x = min(right - 1, center_x + radius)
            min_y = max(top, center_y - radius)
            max_y = min(bottom - 1, center_y + radius)
            if min_x > max_x or min_y > max_y:
                continue

            removed = 0
            for y in range(min_y, max_y + 1):
                for x in range(min_x, max_x + 1):
                    dx = x - center_x
                    dy = y - center_y
                    distance_sq = dx * dx + dy * dy
                    if distance_sq > radius_sq:
                        continue

                    local_x = x - left
                    local_y = y - top
                    if not block.has_solid_cell(local_x, local_y):
                        continue

                    falloff = 1.0 - distance_sq / max(1, radius_sq)
                    roughness = ((x * 37 + y * 53 + self.tick * 11) & 15) / 20
                    chance = 1.0 if explosive else min(0.98, (0.28 + falloff * 0.62 + roughness * 0.25) * damage_scale)
                    if self.rng.random() > chance:
                        continue

                    if block.remove_cell(local_x, local_y):
                        removed += 1
                        self._spawn_block_debris(x, y, explosive)

            if removed == 0:
                continue
            total_removed += removed

            if force_length > 0:
                shove = min(4.8, removed / max(3, radius) * (force_length / 650))
                block.vx += force_x / force_length * shove
                block.vy += force_y / force_length * shove
            else:
                blast_x = (block.x + block.width * 0.5) - center_x
                blast_y = (block.y + block.height * 0.5) - center_y
                blast_len = max(1.0, math.hypot(blast_x, blast_y))
                shove = min(3.2, removed / max(8, radius * radius)) * (4.0 if explosive else 1.4)
                block.vx += blast_x / blast_len * shove
                block.vy += blast_y / blast_len * shove - (0.35 if explosive else 0.0)

            if block.solid_count <= 0:
                if block in self.blocks:
                    self.blocks.remove(block)
                continue
            self._split_block_if_needed(block, center_x, center_y, explosive=explosive)
        return total_removed

    def _spawn_block_debris(self, x: int, y: int, explosive: bool) -> None:
        if not self.in_bounds(x, y):
            return
        roll = self.rng.random()
        if explosive and roll < 0.12:
            element = Element.FIRE
        elif explosive and roll < 0.34:
            element = Element.SMOKE
        elif roll < (0.72 if explosive else 0.58):
            element = Element.GRAVEL
        else:
            element = Element.EMPTY
        self.set_cell_index(self.index(x, y), element)
        if explosive and element != Element.EMPTY:
            self.heat[self.index(x, y)] = min(255, self.heat[self.index(x, y)] + 90)

    def _blast_particles(self, center_x: int, center_y: int, radius: int) -> None:
        radius_sq = radius * radius
        inner_sq = max(1, (radius // 3) * (radius // 3))
        for y in range(max(0, center_y - radius), min(self.height, center_y + radius + 1)):
            for x in range(max(0, center_x - radius), min(self.width, center_x + radius + 1)):
                if self.is_block_cell(x, y):
                    continue
                index = self.index(x, y)
                if self.cells[index] == Element.EMPTY:
                    continue
                dx = x - center_x
                dy = y - center_y
                distance_sq = dx * dx + dy * dy
                if distance_sq > radius_sq:
                    continue
                if distance_sq <= inner_sq:
                    self.set_cell_index(index, Element.SMOKE if self.rng.random() < 0.35 else Element.EMPTY)
                    continue
                distance = max(1.0, math.sqrt(distance_sq))
                push = max(1, round((1.0 - distance_sq / radius_sq) * radius * 0.55))
                target_x = max(0, min(self.width - 1, x + round(dx / distance * push)))
                target_y = max(0, min(self.height - 1, y + round(dy / distance * push)))
                target = self.index(target_x, target_y)
                if target != index and self.cells[target] == Element.EMPTY and not self.is_block_cell(target_x, target_y):
                    self.move(index, target)
                else:
                    self.keep_active(index)

    def _spawn_grenade_blast_particles(self, center_x: int, center_y: int, radius: int) -> None:
        radius_sq = radius * radius
        core_radius = max(2, round(radius * 0.24))
        fire_radius = max(core_radius + 1, round(radius * 0.44))
        core_sq = core_radius * core_radius
        fire_sq = fire_radius * fire_radius

        def stamp(x: int, y: int, element: Element, heat: int) -> None:
            if not self.in_bounds(x, y) or self.is_block_cell(x, y):
                return
            index = self.index(x, y)
            self.set_cell_index(index, element)
            if self.cells[index] != Element.EMPTY:
                self.heat[index] = min(255, max(self.heat[index], heat))

        for y in range(max(0, center_y - radius), min(self.height, center_y + radius + 1)):
            for x in range(max(0, center_x - radius), min(self.width, center_x + radius + 1)):
                if self.is_block_cell(x, y):
                    continue
                dx = x - center_x
                dy = y - center_y
                distance_sq = dx * dx + dy * dy
                if distance_sq > radius_sq:
                    continue

                falloff = 1.0 - distance_sq / max(1, radius_sq)
                vertical = dy / max(1, radius)
                roll = self.rng.random()
                if distance_sq <= core_sq:
                    element = Element.FIRE if roll < 0.50 else (Element.SPARK if roll < 0.66 else Element.SMOKE)
                elif distance_sq <= fire_sq and roll < 0.18 + falloff * 0.28:
                    element = Element.FIRE if roll < 0.10 + falloff * 0.18 else Element.SMOKE
                elif roll < 0.07 * falloff:
                    element = Element.SPARK
                elif roll < 0.18 + falloff * 0.34 + max(0.0, -vertical) * 0.18:
                    element = Element.SMOKE
                elif roll < 0.38 + falloff * 0.18 + max(0.0, vertical) * 0.12:
                    element = Element.ASH
                elif roll < 0.49 + max(0.0, vertical) * 0.14:
                    element = Element.GRAVEL
                else:
                    continue

                stamp(x, y, element, round(70 + 160 * falloff))

        shard_count = max(24, radius * 7)
        for _ in range(shard_count):
            angle = self.rng.random() * math.tau
            distance = self.rng.triangular(radius * 0.35, radius * 1.72, radius * 0.9)
            x = round(center_x + math.cos(angle) * distance)
            y = round(center_y + math.sin(angle) * distance)
            roll = self.rng.random()
            element = Element.SPARK if roll < 0.28 else (Element.GRAVEL if roll < 0.67 else Element.ASH)
            stamp(x, y, element, self.rng.randrange(75, 205))

        plume_count = max(34, radius * 5)
        for _ in range(plume_count):
            angle = -math.pi / 2 + self.rng.uniform(-0.95, 0.95)
            distance = self.rng.triangular(radius * 0.12, radius * 1.25, radius * 0.46)
            rise = self.rng.triangular(0, radius * 0.95, radius * 0.34)
            x = round(center_x + math.cos(angle) * distance + self.rng.uniform(-2.5, 2.5))
            y = round(center_y + math.sin(angle) * distance - rise)
            roll = self.rng.random()
            if roll < 0.035:
                element = Element.FIRE
            elif roll < 0.84:
                element = Element.SMOKE
            else:
                element = Element.ASH
            stamp(x, y, element, self.rng.randrange(95, 230))

        dust_count = max(28, radius * 5)
        for _ in range(dust_count):
            angle = self.rng.random() * math.tau
            distance = self.rng.triangular(radius * 0.55, radius * 1.9, radius * 1.05)
            x = round(center_x + math.cos(angle) * distance)
            y = round(center_y + math.sin(angle) * distance * 0.42 + self.rng.triangular(0, radius * 0.48, radius * 0.18))
            roll = self.rng.random()
            element = Element.ASH if roll < 0.42 else (Element.GRAVEL if roll < 0.76 else Element.SMOKE)
            stamp(x, y, element, self.rng.randrange(45, 135))

    def _shove_particles(
        self,
        center_x: int,
        center_y: int,
        radius: int,
        velocity: tuple[float, float],
        strength: float,
    ) -> None:
        force_x, force_y = velocity
        force_length = math.hypot(force_x, force_y)
        if force_length <= 0:
            return
        direction_x = force_x / force_length
        direction_y = force_y / force_length
        radius_sq = radius * radius
        push_base = max(1, min(8, round(strength * 4)))
        for y in range(max(0, center_y - radius), min(self.height, center_y + radius + 1)):
            for x in range(max(0, center_x - radius), min(self.width, center_x + radius + 1)):
                if self.is_block_cell(x, y):
                    continue
                index = self.index(x, y)
                if self.cells[index] == Element.EMPTY:
                    continue
                dx = x - center_x
                dy = y - center_y
                distance_sq = dx * dx + dy * dy
                if distance_sq > radius_sq:
                    continue
                falloff = 1.0 - distance_sq / max(1, radius_sq)
                push = max(1, round(push_base * falloff))
                side = self.rng.choice((-1, 0, 1))
                target_x = max(0, min(self.width - 1, x + round(direction_x * push - direction_y * side)))
                target_y = max(0, min(self.height - 1, y + round(direction_y * push + direction_x * side)))
                target = self.index(target_x, target_y)
                if target != index and self.cells[target] == Element.EMPTY and not self.is_block_cell(target_x, target_y):
                    self.move(index, target)
                else:
                    self.keep_active(index)

    def _split_block_if_needed(self, block: PhysicsBlock, center_x: int, center_y: int, *, explosive: bool) -> None:
        if block not in self.blocks or block.width * block.height > 90_000:
            return

        components = self._solid_components(block)
        if len(components) <= 1:
            return

        self.blocks.remove(block)
        for component in components:
            if len(component) <= 2:
                self._component_to_debris(block, component, explosive)
                continue

            xs = [index % block.width for index in component]
            ys = [index // block.width for index in component]
            min_x = min(xs)
            max_x = max(xs)
            min_y = min(ys)
            max_y = max(ys)
            new_width = max_x - min_x + 1
            new_height = max_y - min_y + 1
            shifted = {(index % block.width - min_x, index // block.width - min_y) for index in component}
            destroyed: set[int] = set()
            for y in range(new_height):
                for x in range(new_width):
                    if (x, y) not in shifted:
                        destroyed.add(y * new_width + x)

            world_x = block.x + min_x
            world_y = block.y + min_y
            chunk_dx = (world_x + new_width * 0.5) - center_x
            chunk_dy = (world_y + new_height * 0.5) - center_y
            chunk_len = max(1.0, math.hypot(chunk_dx, chunk_dy))
            impulse = 1.0 if explosive else 0.28
            chunk = PhysicsBlock(
                world_x,
                world_y,
                new_width,
                new_height,
                vx=block.vx + chunk_dx / chunk_len * impulse,
                vy=block.vy + chunk_dy / chunk_len * impulse,
                material=block.material,
                destroyed=destroyed,
                damage_version=1,
            )
            self.blocks.append(chunk)
            self.activate_block_neighbors(chunk)

    def _solid_components(self, block: PhysicsBlock) -> list[set[int]]:
        remaining = set(range(block.width * block.height))
        remaining.difference_update(block.destroyed)
        components: list[set[int]] = []
        while remaining:
            seed = remaining.pop()
            component = {seed}
            stack = [seed]
            while stack:
                current = stack.pop()
                x = current % block.width
                y = current // block.width
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if not (0 <= nx < block.width and 0 <= ny < block.height):
                        continue
                    neighbor = ny * block.width + nx
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        component.add(neighbor)
                        stack.append(neighbor)
            components.append(component)
        return components

    def _component_to_debris(self, block: PhysicsBlock, component: set[int], explosive: bool) -> None:
        left, top, _, _ = self._block_bounds(block)
        for local in component:
            x = left + local % block.width
            y = top + local // block.width
            self._spawn_block_debris(x, y, explosive)

    def begin_block_drag(self, pos: tuple[int, int], window_size: tuple[int, int]) -> None:
        self.begin_block_draft(pos, window_size)

    def drag_block_to(self, pos: tuple[int, int], window_size: tuple[int, int]) -> None:
        if self.block_draft is not None:
            self.update_block_draft(pos, window_size)
            return

        block = self.dragged_block
        if block is None:
            return
        cell_x, cell_y = self.pixel_to_cell(pos, window_size)
        old_x = block.x
        old_y = block.y
        block.x = cell_x - block.grab_x
        block.y = cell_y - block.grab_y
        self._clamp_block(block)
        block.vx = (block.x - old_x) * 0.65
        block.vy = (block.y - old_y) * 0.65
        self._displace_particles_from_block(block)
        self.activate_block_neighbors(block)

    def end_block_drag(self) -> None:
        if self.block_draft is not None:
            self.finish_block_draft()
            return

        if self.dragged_block is not None:
            self.dragged_block.dragging = False
            self.activate_block_neighbors(self.dragged_block)
        self.dragged_block = None

    def begin_block_draft(self, pos: tuple[int, int], window_size: tuple[int, int]) -> None:
        cell_x, cell_y = self.pixel_to_cell(pos, window_size)
        cell_x = max(0, min(self.width - 1, cell_x))
        cell_y = max(0, min(self.height - 1, cell_y))
        self.dragged_block = None
        self.block_draft = BlockDraft(cell_x, cell_y, cell_x, cell_y)

    def update_block_draft(self, pos: tuple[int, int], window_size: tuple[int, int]) -> None:
        if self.block_draft is None:
            return
        cell_x, cell_y = self.pixel_to_cell(pos, window_size)
        self.block_draft.end_x = max(0, min(self.width - 1, cell_x))
        self.block_draft.end_y = max(0, min(self.height - 1, cell_y))

    def finish_block_draft(self) -> None:
        draft = self.block_draft
        self.block_draft = None
        if draft is None:
            return

        left, top, right, bottom = self._draft_bounds(draft)
        if right - left < MIN_BLOCK_SIZE or bottom - top < MIN_BLOCK_SIZE:
            return

        block = PhysicsBlock(float(left), float(top), right - left, bottom - top)
        self._clamp_block(block)
        self.blocks.append(block)
        self._displace_particles_from_block(block)
        self.activate_block_neighbors(block)

    def cancel_block_draft(self) -> None:
        self.block_draft = None

    def block_at_cell(self, x: int, y: int) -> PhysicsBlock | None:
        for block in reversed(self.blocks):
            left, top, right, bottom = self._block_bounds(block)
            if left <= x < right and top <= y < bottom:
                return block
        return None

    def is_block_index(self, index: int) -> bool:
        if not self.blocks:
            return False
        return self.is_block_cell(index % self.width, index // self.width)

    def is_block_cell(self, x: int, y: int) -> bool:
        for block in self.blocks:
            left, top, right, bottom = self._block_bounds(block)
            if left <= x < right and top <= y < bottom and block.has_solid_cell(x - left, y - top):
                return True
        return False

    def update_blocks(self) -> None:
        if not self.blocks:
            return
        for block in self.blocks:
            if block.dragging:
                self._displace_particles_from_block(block)
                self.activate_block_neighbors(block)
                continue

            block.vy = min(BLOCK_MAX_SPEED, block.vy + BLOCK_GRAVITY)
            block.vx *= 0.985
            if abs(block.vx) < 0.015:
                block.vx = 0.0

            self._move_block_axis(block, block.vx, 0.0)
            if self._block_has_support(block, block.vy):
                block.vy = 0.0
            else:
                self._move_block_axis(block, 0.0, block.vy)

            self._displace_particles_from_block(block)
            self.activate_block_neighbors(block)

    def _move_block_axis(self, block: PhysicsBlock, dx: float, dy: float) -> None:
        if dx == 0.0 and dy == 0.0:
            return
        block.x += dx
        block.y += dy
        if block.x < 0:
            block.x = 0
            block.vx = 0.0
        elif block.x + block.width > self.width:
            block.x = self.width - block.width
            block.vx = 0.0
        if block.y < 0:
            block.y = 0
            block.vy = 0.0
        elif block.y + block.height > self.height:
            block.y = self.height - block.height
            block.vy = 0.0

        for other in self.blocks:
            if other is block or not self._blocks_overlap(block, other):
                continue
            if dy > 0:
                block.y = other.y - block.height
                block.vy = 0.0
            elif dy < 0:
                block.y = other.y + other.height
                block.vy = 0.0
            elif dx > 0:
                block.x = other.x - block.width
                block.vx = 0.0
            elif dx < 0:
                block.x = other.x + other.width
                block.vx = 0.0
            self._clamp_block(block)

    def _block_has_support(self, block: PhysicsBlock, next_vy: float) -> bool:
        if next_vy <= 0:
            return False
        test_bottom = int(math.floor(block.y + block.height + next_vy))
        if test_bottom >= self.height:
            block.y = self.height - block.height
            return True

        left, _, right, _ = self._block_bounds(block)
        support = 0
        for x in range(left, right):
            if not self.in_bounds(x, test_bottom):
                continue
            local_x = x - left
            if not any(block.has_solid_cell(local_x, local_y) for local_y in range(block.height - 1, -1, -1)):
                continue
            index = self.index(x, test_bottom)
            cell = self.cells[index]
            if cell in SOLIDS or cell in POWDERS:
                support += 1
        return support >= max(1, block.width // 4)

    def _displace_particles_from_block(self, block: PhysicsBlock) -> None:
        left, top, right, bottom = self._block_bounds(block)
        for y in range(top, bottom):
            for x in range(left, right):
                if not self.in_bounds(x, y):
                    continue
                if not block.has_solid_cell(x - left, y - top):
                    continue
                source = self.index(x, y)
                if self.cells[source] == Element.EMPTY:
                    continue
                target = self._escape_cell_for_block(block, x, y)
                if target is None:
                    self.set_cell_index(source, Element.EMPTY)
                else:
                    self.move(source, target)

    def _escape_cell_for_block(self, block: PhysicsBlock, x: int, y: int) -> int | None:
        left, top, right, bottom = self._block_bounds(block)
        edges = (
            (y - top, "top"),
            (bottom - 1 - y, "bottom"),
            (x - left, "left"),
            (right - 1 - x, "right"),
        )
        for _, side in sorted(edges):
            for spread in range(0, 9):
                offsets = range(-spread, spread + 1) if spread else (0,)
                for offset in offsets:
                    if side == "top":
                        candidate = (x + offset, top - 1 - spread)
                    elif side == "bottom":
                        candidate = (x + offset, bottom + spread)
                    elif side == "left":
                        candidate = (left - 1 - spread, y + offset)
                    else:
                        candidate = (right + spread, y + offset)
                    target = self._free_displacement_index(*candidate)
                    if target is not None:
                        return target
        return None

    def _free_displacement_index(self, x: int, y: int) -> int | None:
        if not self.in_bounds(x, y) or self.is_block_cell(x, y):
            return None
        index = self.index(x, y)
        return index if self.cells[index] == Element.EMPTY else None

    def activate_block_neighbors(self, block: PhysicsBlock) -> None:
        left, top, right, bottom = self._block_bounds(block)
        for x in range(left - 1, right + 1):
            for y in (top - 1, bottom):
                if self.in_bounds(x, y):
                    self.activate_around_index(self.index(x, y))
        for y in range(top, bottom):
            for x in (left - 1, right):
                if self.in_bounds(x, y):
                    self.activate_around_index(self.index(x, y))

    def _block_bounds(self, block: PhysicsBlock) -> tuple[int, int, int, int]:
        left = max(0, int(math.floor(block.x)))
        top = max(0, int(math.floor(block.y)))
        right = min(self.width, int(math.ceil(block.x + block.width)))
        bottom = min(self.height, int(math.ceil(block.y + block.height)))
        return left, top, right, bottom

    def _draft_bounds(self, draft: BlockDraft) -> tuple[int, int, int, int]:
        left = max(0, min(draft.start_x, draft.end_x))
        top = max(0, min(draft.start_y, draft.end_y))
        right = min(self.width, max(draft.start_x, draft.end_x) + 1)
        bottom = min(self.height, max(draft.start_y, draft.end_y) + 1)
        return left, top, right, bottom

    def _clamp_block(self, block: PhysicsBlock) -> None:
        block.x = max(0.0, min(float(self.width - block.width), block.x))
        block.y = max(0.0, min(float(self.height - block.height), block.y))

    def _blocks_overlap(self, first: PhysicsBlock, second: PhysicsBlock) -> bool:
        return (
            first.x < second.x + second.width
            and first.x + first.width > second.x
            and first.y < second.y + second.height
            and first.y + first.height > second.y
        )

    def add_rain(self) -> None:
        drops = max(1, self.width // 70)
        for _ in range(drops):
            x = self.rng.randrange(self.width)
            radius = self.rng.choice((0, 0, 1))
            for dx in range(-radius, radius + 1):
                nx = x + dx
                if self.in_bounds(nx, 0):
                    self.set_cell(nx, 0, Element.WATER)

    def _wake_unsettled_cells(self) -> None:
        if not self.occupied:
            return
        index = self.idle_scan_cursor % self.size
        checks = min(IDLE_WAKE_CHECKS, self.size)
        woken = 0
        for _ in range(checks):
            if self._cell_can_still_move(index):
                self.keep_active(index)
                woken += 1
                if woken >= IDLE_WAKE_LIMIT:
                    index = (index + 1) % self.size
                    break
            index = (index + 1) % self.size
        self.idle_scan_cursor = index

    def _cell_can_still_move(self, index: int) -> bool:
        element = self.cells[index]
        if element == Element.EMPTY:
            return False
        if element in GASES or element in ENERGY_ELEMENTS:
            return True

        x = index % self.width
        y = index // self.width
        if element in POWDERS:
            if self._idle_open_cell(x, y + 1):
                return True
            return (
                self._idle_open_cell(x - 1, y) and self._idle_open_cell(x - 1, y + 1)
            ) or (
                self._idle_open_cell(x + 1, y) and self._idle_open_cell(x + 1, y + 1)
            )
        if element in LIQUIDS:
            return (
                self._idle_open_cell(x, y + 1)
                or self._idle_open_cell(x - 1, y)
                or self._idle_open_cell(x + 1, y)
                or self._idle_open_cell(x - 1, y + 1)
                or self._idle_open_cell(x + 1, y + 1)
            )
        return False

    def _idle_open_cell(self, x: int, y: int) -> bool:
        if not self.in_bounds(x, y) or self.is_block_cell(x, y):
            return False
        return self.cells[self.index(x, y)] == Element.EMPTY

    def step(self) -> None:
        self.update_blocks()
        if not self.active:
            self._wake_unsettled_cells()
        update_world(self)
        self.tick += 1
        if self.tick > 1_000_000:
            self.tick = 1
            self.updated[:] = [0] * self.size

    def settled_ratio(self) -> float:
        return len(self.occupied) / max(1, self.size)

    def brush_world_radius(self, radius: int, window_size: tuple[int, int]) -> int:
        screen_cell = min(window_size[0] / self.width, window_size[1] / self.height)
        return max(1, math.ceil(radius * screen_cell))
