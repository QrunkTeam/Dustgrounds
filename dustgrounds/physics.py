from __future__ import annotations

from typing import TYPE_CHECKING

from .config import MAX_ACTIVE_CELLS_PER_STEP
from .elements import (
    CARBONATES,
    CORROSIVES,
    ELEMENTS,
    ENERGY,
    ENERGY_ELEMENTS,
    FLAMMABLES,
    GAS,
    GASES,
    LIQUID,
    LIQUIDS,
    METALS,
    POWDER,
    POWDERS,
    SOLID,
    WATER_LIKE,
    Element,
)

if TYPE_CHECKING:
    from .world import World


DIRECT_NEIGHBORS = ((0, 1), (-1, 0), (1, 0), (0, -1))
ALL_NEIGHBORS = ((0, 1), (-1, 0), (1, 0), (0, -1), (-1, -1), (1, -1), (-1, 1), (1, 1))
AIR_DENSITY = 12
HOT_ELEMENTS = {Element.LAVA, Element.FIRE, Element.SPARK}
THERMAL_SCAN_ELEMENTS = HOT_ELEMENTS | WATER_LIKE | {Element.LIQUID_NITROGEN, Element.ICE, Element.SNOW, Element.ICE_CRYSTALS}
ACID_BASE_SCAN_ELEMENTS = {
    Element.ACID,
    Element.VINEGAR,
    Element.BASE,
    Element.BLEACH,
    Element.AMMONIA_SOLUTION,
    Element.AMMONIA_GAS,
}
REACTION_SCAN_ELEMENTS = (
    ENERGY_ELEMENTS
    | WATER_LIKE
    | CORROSIVES
    | {
        Element.LAVA,
        Element.FIRE,
        Element.SPARK,
        Element.LIQUID_NITROGEN,
        Element.LIQUID_OXYGEN,
        Element.LIQUID_HYDROGEN,
        Element.BLEACH,
        Element.AMMONIA_SOLUTION,
        Element.AMMONIA_GAS,
        Element.ACID,
        Element.BASE,
        Element.VINEGAR,
    }
)


def update_world(world: "World") -> None:
    if not world.active:
        return

    active = world.take_active()
    if len(active) > MAX_ACTIVE_CELLS_PER_STEP:
        active, deferred = _split_active_batch(world, active, MAX_ACTIVE_CELLS_PER_STEP)
        for index in deferred:
            world.keep_active(index)
    active.sort(reverse=True)

    for index in active:
        if index < 0 or index >= world.size or world.updated[index] == world.tick:
            continue
        if world.is_block_index(index):
            continue

        element = world.cells[index]
        if element == Element.EMPTY:
            continue

        keep_alive = _age_cell(world, index)
        element = world.cells[index]
        if element == Element.EMPTY:
            continue

        x = index % world.width
        y = index // world.width
        if _needs_reaction_scan(world, index, element) and _apply_reactions(world, x, y, index):
            continue

        element = world.cells[index]
        if element == Element.EMPTY:
            continue

        info = ELEMENTS[element]
        moved = False
        if info.state == POWDER:
            moved = _update_powder(world, x, y, index)
        elif info.state == LIQUID:
            moved = _update_liquid(world, x, y, index)
        elif info.state == GAS:
            moved = _update_gas(world, x, y, index)
        elif info.state == ENERGY:
            moved = _update_energy(world, x, y, index)

        if not moved and (keep_alive or _should_keep_active(world, x, y, index, info.state)):
            world.keep_active(index)


def _age_cell(world: "World", index: int) -> bool:
    element = world.cells[index]
    info = ELEMENTS[element]
    keep_alive = False
    if info.decay:
        world.heat[index] = max(0, world.heat[index] - info.decay)
        if world.heat[index] <= 0:
            world.set_cell_index(index, info.decay_to or Element.EMPTY)
            return False
        keep_alive = True
    elif world.heat[index] > info.initial_heat:
        world.heat[index] = max(info.initial_heat, world.heat[index] - 2)
        keep_alive = world.heat[index] > info.initial_heat
    elif world.heat[index] > 0 and info.initial_heat == 0:
        world.heat[index] = max(0, world.heat[index] - 2)
        keep_alive = world.heat[index] > 0

    if world.moisture[index] > 0:
        world.moisture[index] = max(0, world.moisture[index] - 1)
        keep_alive = keep_alive or world.moisture[index] > 0
    return keep_alive


def _split_active_batch(world: "World", active: list[int], budget: int) -> tuple[list[int], list[int]]:
    offset = (world.tick * budget) % len(active)
    end = offset + budget
    if end <= len(active):
        selected = active[offset:end]
        deferred = active[:offset]
        deferred.extend(active[end:])
        return selected, deferred

    wrapped = end - len(active)
    selected = active[offset:]
    selected.extend(active[:wrapped])
    return selected, active[wrapped:offset]


def _needs_reaction_scan(world: "World", index: int, element: Element) -> bool:
    return element in REACTION_SCAN_ELEMENTS or world.heat[index] > 160


def _should_keep_active(world: "World", x: int, y: int, index: int, state: str) -> bool:
    element = world.cells[index]
    if element == Element.EMPTY:
        return False
    if state in (GAS, ENERGY):
        return True
    if state == POWDER:
        below = _target_index(world, x, y + 1)
        if below is not None and _can_displace(world, element, below):
            return True
        for dx in (-1, 1):
            diagonal = _target_index(world, x + dx, y + 1)
            side = _target_index(world, x + dx, y)
            if diagonal is not None and side is not None and _can_displace(world, element, diagonal):
                if _side_open_for_powder(world, element, side):
                    return True
        return False
    if state == LIQUID:
        below = _target_index(world, x, y + 1)
        if below is not None and _can_displace(world, element, below):
            return True
        for dx in (-1, 1):
            side = _target_index(world, x + dx, y)
            diagonal = _target_index(world, x + dx, y + 1)
            if side is not None and _can_displace(world, element, side):
                return True
            if diagonal is not None and _can_displace(world, element, diagonal):
                return True
    return False


def _apply_reactions(world: "World", x: int, y: int, index: int) -> bool:
    element = world.cells[index]
    info = ELEMENTS[element]
    heat = world.heat[index]

    for dx, dy in ALL_NEIGHBORS:
        target = _target_index(world, x + dx, y + dy)
        if target is None:
            continue
        other = world.cells[target]
        if other == Element.EMPTY:
            continue

        other_heat = world.heat[target]
        if (
            element in THERMAL_SCAN_ELEMENTS
            or other in THERMAL_SCAN_ELEMENTS
            or heat > 180
            or other_heat > 180
        ) and _thermal_reactions(world, index, target, element, other):
            return True
        if (element in WATER_LIKE or other in WATER_LIKE) and _water_reactions(world, index, target, element, other):
            return True
        if (
            element in ACID_BASE_SCAN_ELEMENTS
            or other in ACID_BASE_SCAN_ELEMENTS
            or element in CARBONATES
            or other in CARBONATES
        ) and _acid_base_reactions(world, index, target, element, other):
            return True
        if (element in HOT_ELEMENTS or other in HOT_ELEMENTS) and _combustion_reactions(world, index, target, element, other):
            return True
        if (element in CORROSIVES or other in CORROSIVES) and _corrosion_reactions(world, index, target, element, other):
            return True

    if info.state == ENERGY:
        _radiate_heat(world, x, y, index)
    return False


def _thermal_reactions(world: "World", index: int, target: int, element: Element, other: Element) -> bool:
    hot = element in HOT_ELEMENTS or world.heat[index] > 180
    other_hot = other in HOT_ELEMENTS or world.heat[target] > 180

    if element in WATER_LIKE and other == Element.LAVA:
        world.set_cell_index(index, Element.STEAM)
        world.set_cell_index(target, Element.OBSIDIAN)
        world.updated[index] = world.tick
        world.updated[target] = world.tick
        return True
    if other in WATER_LIKE and element == Element.LAVA:
        world.set_cell_index(target, Element.STEAM)
        world.set_cell_index(index, Element.OBSIDIAN)
        world.updated[index] = world.tick
        world.updated[target] = world.tick
        return True

    if hot and other in (Element.ICE, Element.SNOW, Element.ICE_CRYSTALS):
        world.set_cell_index(target, Element.WATER if other != Element.ICE_CRYSTALS else Element.STEAM)
        world.updated[target] = world.tick
        return False
    if other_hot and element in (Element.ICE, Element.SNOW, Element.ICE_CRYSTALS):
        world.set_cell_index(index, Element.WATER if element != Element.ICE_CRYSTALS else Element.STEAM)
        world.updated[index] = world.tick
        return True

    if element == Element.LIQUID_NITROGEN and other in WATER_LIKE:
        world.set_cell_index(target, Element.ICE)
        world.set_cell_index(index, Element.NITROGEN)
        return True
    if other == Element.LIQUID_NITROGEN and element in WATER_LIKE:
        world.set_cell_index(index, Element.ICE)
        world.set_cell_index(target, Element.NITROGEN)
        return True
    return False


def _water_reactions(world: "World", index: int, target: int, element: Element, other: Element) -> bool:
    if element in WATER_LIKE:
        water_index, material_index = index, target
        material = other
    elif other in WATER_LIKE:
        water_index, material_index = target, index
        material = element
    else:
        return False

    if material == Element.SALT:
        world.set_cell_index(water_index, Element.SALT_WATER)
        world.set_cell_index(material_index, Element.EMPTY)
        return True
    if material == Element.SUGAR and world.rng.random() < 0.12:
        world.set_cell_index(material_index, Element.EMPTY)
        return True
    if material == Element.CEMENT_POWDER:
        world.set_cell_index(material_index, Element.CONCRETE)
        world.set_cell_index(water_index, Element.EMPTY)
        return True
    if material in (Element.DIRT, Element.CLAY, Element.SILT, Element.LOAM, Element.PEAT):
        world.set_cell_index(material_index, Element.MUD)
        if world.rng.random() < 0.35:
            world.set_cell_index(water_index, Element.EMPTY)
        return True
    if material in (Element.SODIUM, Element.POTASSIUM):
        world.set_cell_index(material_index, Element.FIRE)
        world.set_cell_index(water_index, Element.HYDROGEN)
        return True
    return False


def _acid_base_reactions(world: "World", index: int, target: int, element: Element, other: Element) -> bool:
    if {element, other} & {Element.ACID, Element.VINEGAR} and other in CARBONATES:
        world.set_cell_index(target, Element.CARBON_DIOXIDE)
        world.set_cell_index(index, Element.GYPSUM_POWDER if element == Element.ACID else Element.WATER)
        return True
    if {element, other} & {Element.ACID, Element.VINEGAR} and element in CARBONATES:
        world.set_cell_index(index, Element.CARBON_DIOXIDE)
        world.set_cell_index(target, Element.GYPSUM_POWDER if other == Element.ACID else Element.WATER)
        return True

    if {element, other} == {Element.ACID, Element.BASE}:
        world.set_cell_index(index, Element.SALT_WATER)
        world.set_cell_index(target, Element.EMPTY)
        return True
    if {element, other} & {Element.BLEACH} and {element, other} & {Element.AMMONIA_SOLUTION, Element.AMMONIA_GAS, Element.ACID}:
        world.set_cell_index(index, Element.CHLORINE_GAS)
        world.set_cell_index(target, Element.EMPTY)
        return True
    return False


def _combustion_reactions(world: "World", index: int, target: int, element: Element, other: Element) -> bool:
    if element in HOT_ELEMENTS:
        hot_index, fuel_index = index, target
        fuel = other
    elif other in HOT_ELEMENTS:
        hot_index, fuel_index = target, index
        fuel = element
    else:
        return False

    if fuel == Element.OXYGEN:
        world.heat[hot_index] = min(255, world.heat[hot_index] + 35)
        return False

    if fuel in (Element.HYDROGEN, Element.LIQUID_HYDROGEN) and _neighbor_contains(world, target, Element.OXYGEN):
        world.set_cell_index(fuel_index, Element.STEAM)
        world.set_cell_index(hot_index, Element.FIRE)
        return True

    if fuel in FLAMMABLES and world.rng.random() < _ignition_chance(world, fuel, hot_index):
        info = ELEMENTS[fuel]
        if info.state == GAS:
            world.set_cell_index(fuel_index, Element.FIRE)
        elif info.state == LIQUID and fuel in (Element.GASOLINE, Element.ETHANOL, Element.OIL, Element.RESIN, Element.MOLTEN_WAX):
            world.set_cell_index(fuel_index, Element.FIRE)
        elif fuel in (Element.MAGNESIUM, Element.ALUMINUM_POWDER):
            world.set_cell_index(fuel_index, Element.SPARK)
            world.heat[fuel_index] = 255
        else:
            flame_chance = min(0.74, 0.18 + info.flammable / 175)
            if world.rng.random() < flame_chance:
                world.set_cell_index(fuel_index, Element.FIRE)
            else:
                world.set_cell_index(fuel_index, Element.ASH if world.rng.random() < 0.55 else Element.SMOKE)
        return True

    if fuel == Element.SULFUR_POWDER:
        world.set_cell_index(fuel_index, Element.SULFUR_DIOXIDE)
        return True
    return False


def _corrosion_reactions(world: "World", index: int, target: int, element: Element, other: Element) -> bool:
    if element in CORROSIVES:
        corrosive, material_index, material = element, target, other
    elif other in CORROSIVES:
        corrosive, material_index, material = other, index, element
    else:
        return False

    corrosive_info = ELEMENTS[corrosive]
    if material in METALS and material != Element.GOLD and world.rng.random() < corrosive_info.corrosive / 450:
        world.set_cell_index(material_index, Element.RUST_POWDER if material in (Element.IRON, Element.STEEL, Element.IRON_FILINGS) else Element.SLURRY)
        return True
    if material in FLAMMABLES and corrosive_info.corrosive > 60 and world.rng.random() < 0.08:
        world.set_cell_index(material_index, Element.SLURRY if ELEMENTS[material].state != GAS else Element.SMOKE)
        return True
    return False


def _update_powder(world: "World", x: int, y: int, index: int) -> bool:
    element = world.cells[index]
    below = _target_index(world, x, y + 1)
    if below is not None and _can_displace(world, element, below):
        _enter_cell(world, index, below)
        return True

    slide_bias = 0.72 if world.moisture[index] < 80 else 0.42
    if world.rng.random() > slide_bias:
        return False

    for dx in _side_order(world):
        diagonal = _target_index(world, x + dx, y + 1)
        side = _target_index(world, x + dx, y)
        if diagonal is None or side is None:
            continue
        if _can_displace(world, element, diagonal) and _side_open_for_powder(world, element, side):
            _enter_cell(world, index, diagonal)
            return True
    return False


def _update_liquid(world: "World", x: int, y: int, index: int) -> bool:
    element = world.cells[index]
    info = ELEMENTS[element]
    flow_chance = max(0.12, 1.0 - info.viscosity)

    below = _target_index(world, x, y + 1)
    if below is not None and _can_displace(world, element, below) and world.rng.random() < max(0.25, flow_chance):
        _enter_cell(world, index, below)
        return True

    for dx in _side_order(world):
        diagonal = _target_index(world, x + dx, y + 1)
        if diagonal is not None and _can_displace(world, element, diagonal) and world.rng.random() < flow_chance:
            _enter_cell(world, index, diagonal)
            return True

    if world.rng.random() < flow_chance:
        return _flow_sideways(world, x, y, index, max_distance=max(1, info.spread), flow_chance=flow_chance)
    return False


def _update_gas(world: "World", x: int, y: int, index: int) -> bool:
    element = world.cells[index]
    info = ELEMENTS[element]
    vertical = 1 if info.density > AIR_DENSITY else -1
    primary = _target_index(world, x, y + vertical)
    if primary is not None and _can_displace(world, element, primary):
        _enter_cell(world, index, primary)
        return True

    for dx in _side_order(world):
        diagonal = _target_index(world, x + dx, y + vertical)
        if diagonal is not None and _can_displace(world, element, diagonal):
            _enter_cell(world, index, diagonal)
            return True

    return _flow_sideways(world, x, y, index, max_distance=max(2, info.spread), flow_chance=0.65)


def _update_energy(world: "World", x: int, y: int, index: int) -> bool:
    element = world.cells[index]
    if element == Element.FIRE:
        return _update_fire(world, x, y, index)
    if element == Element.SPARK:
        return _update_spark(world, x, y, index)

    _radiate_heat(world, x, y, index)
    if world.rng.random() < 0.72:
        target_y = y - 1 if world.rng.random() < 0.8 else y + world.rng.choice((-1, 0, 1))
        target_x = x + world.rng.choice((-1, 0, 1))
        target = _target_index(world, target_x, target_y)
        if target is not None and _can_displace(world, element, target):
            _enter_cell(world, index, target)
            return True
    return False


def _update_fire(world: "World", x: int, y: int, index: int) -> bool:
    _radiate_heat(world, x, y, index)
    if world.rng.random() < 0.16:
        _vent_fire_exhaust(world, x, y, index)

    has_oxygen = _neighbor_contains_index(world, index, Element.OXYGEN)
    if has_oxygen:
        world.heat[index] = min(255, world.heat[index] + 10)
    elif world.rng.random() < 0.14:
        world.heat[index] = max(0, world.heat[index] - 8)

    if world.heat[index] < 82 and world.rng.random() < 0.42:
        world.set_cell_index(index, Element.SMOKE if world.rng.random() < 0.82 else Element.ASH)
        return True

    side_a, side_b = _side_order(world)
    candidates = (
        (x, y - 1),
        (x + side_a, y - 1),
        (x + side_b, y - 1),
        (x + side_a, y),
        (x + side_b, y),
        (x + side_a, y + 1),
    )
    for target_x, target_y in candidates:
        target = _target_index(world, target_x, target_y)
        if target is not None and _can_displace(world, Element.FIRE, target):
            _enter_cell(world, index, target)
            return True
    return False


def _update_spark(world: "World", x: int, y: int, index: int) -> bool:
    _radiate_heat(world, x, y, index)
    side_a, side_b = _side_order(world)
    vertical = -1 if world.rng.random() < 0.62 else world.rng.choice((-1, 0, 1))
    candidates = (
        (x + side_a, y + vertical),
        (x + side_b, y + vertical),
        (x, y + vertical),
        (x + side_a, y),
        (x + side_b, y),
    )
    for target_x, target_y in candidates:
        target = _target_index(world, target_x, target_y)
        if target is not None and _can_displace(world, Element.SPARK, target):
            _enter_cell(world, index, target)
            return True
    if world.heat[index] < 95 and world.rng.random() < 0.18:
        world.set_cell_index(index, Element.FIRE if world.rng.random() < 0.22 else Element.EMPTY)
        return True
    return False


def _vent_fire_exhaust(world: "World", x: int, y: int, index: int) -> None:
    element = Element.SMOKE if world.rng.random() < 0.78 else Element.ASH
    for target_x, target_y in ((x, y + 1), (x - 1, y + 1), (x + 1, y + 1), (x, y)):
        target = _target_index(world, target_x, target_y)
        if target is not None and world.cells[target] == Element.EMPTY and not world.is_block_index(target):
            world.set_cell_index(target, element)
            world.heat[target] = max(world.heat[target], min(150, 45 + world.heat[index] // 2))
            return


def _flow_sideways(world: "World", x: int, y: int, index: int, max_distance: int, flow_chance: float) -> bool:
    element = world.cells[index]
    best_targets: list[int] = []
    for dx in _side_order(world):
        for distance in range(1, max_distance + 1):
            nx = x + dx * distance
            target = _target_index(world, nx, y)
            if target is None:
                break
            if not _can_displace(world, element, target):
                break
            below = _target_index(world, nx, y + 1)
            if below is not None and _can_displace(world, element, below):
                best_targets.append(target)
                break
            if distance == 1 or world.rng.random() < flow_chance:
                best_targets.append(target)
                break

    if best_targets:
        _enter_cell(world, index, world.rng.choice(best_targets))
        return True
    return False


def _radiate_heat(world: "World", x: int, y: int, index: int) -> None:
    for dx, dy in ALL_NEIGHBORS:
        target = _target_index(world, x + dx, y + dy)
        if target is None or world.cells[target] == Element.EMPTY:
            continue
        world.heat[target] = min(255, world.heat[target] + 9)


def _ignition_chance(world: "World", fuel: Element, hot_index: int) -> float:
    fuel_info = ELEMENTS[fuel]
    heat = world.heat[hot_index]
    oxygen_bonus = 0.18 if _neighbor_contains_index(world, hot_index, Element.OXYGEN) else 0.0
    return min(0.9, fuel_info.flammable / 220 + heat / 800 + oxygen_bonus)


def _side_open_for_powder(world: "World", element: Element, side: int) -> bool:
    target = world.cells[side]
    return target == Element.EMPTY or _can_displace(world, element, side)


def _can_displace(world: "World", source: Element, target_index: int) -> bool:
    if world.is_block_index(target_index):
        return False

    target = world.cells[target_index]
    if target == Element.EMPTY:
        return True

    source_info = ELEMENTS[source]
    target_info = ELEMENTS[target]
    if target_info.state == GAS and source_info.state != GAS:
        return True
    if source_info.state == GAS and target_info.state == GAS:
        if source_info.density < AIR_DENSITY:
            return source_info.density < target_info.density
        return source_info.density > target_info.density
    if source_info.state in (POWDER, LIQUID) and target_info.state == LIQUID:
        return source_info.density > target_info.density + 80
    if source_info.state == ENERGY and target_info.state in (GAS, LIQUID):
        return True
    return False


def _enter_cell(world: "World", source: int, target: int) -> None:
    if world.cells[target] == Element.EMPTY:
        world.move(source, target)
    else:
        world.swap(source, target)


def _neighbor_contains(world: "World", index: int, element: Element) -> bool:
    return _neighbor_contains_index(world, index, element)


def _neighbor_contains_index(world: "World", index: int, element: Element) -> bool:
    x = index % world.width
    y = index // world.width
    for dx, dy in ALL_NEIGHBORS:
        target = _target_index(world, x + dx, y + dy)
        if target is not None and world.cells[target] == element:
            return True
    return False


def _target_index(world: "World", x: int, y: int) -> int | None:
    if 0 <= x < world.width and 0 <= y < world.height:
        return y * world.width + x
    return None


def _side_order(world: "World") -> tuple[int, int]:
    return (-1, 1) if world.rng.random() < 0.5 else (1, -1)
