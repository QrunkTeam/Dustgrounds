from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

import pygame

from .elements import POWDERS, SOLIDS, Element
from .ui import TOOL_SPAWN, TOOL_VACUUM


PLAYER_WIDTH = 8.0
PLAYER_HEIGHT = 33.0
PLAYER_GRAVITY = 138.0
PLAYER_WALK_SPEED = 43.0
PLAYER_RUN_SPEED = 58.0
PLAYER_ACCELERATION = 360.0
PLAYER_AIR_ACCELERATION = 190.0
PLAYER_FRICTION = 18.0
PLAYER_AIR_FRICTION = 2.8
PLAYER_JUMP_SPEED = 67.0
PLAYER_MAX_FALL_SPEED = 96.0
PLAYER_REACH = 105
PLAYER_USE_RADIUS_SCALE = 0.55
PLAYER_ARM_GAP = 2.9
PLAYER_SKIN = 0.35


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _point(vector: pygame.Vector2) -> tuple[int, int]:
    return round(vector.x), round(vector.y)


def _rect_from_world(
    x: float,
    y: float,
    width: float,
    height: float,
    scale_x: float,
    scale_y: float,
) -> pygame.Rect:
    return pygame.Rect(
        round(x * scale_x),
        round(y * scale_y),
        max(1, round(width * scale_x)),
        max(1, round(height * scale_y)),
    )


@dataclass
class Player:
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1
    on_ground: bool = False
    jump_down: bool = False
    using_tool: bool = False
    step_cycle: float = 0.0
    aim_target: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))

    @classmethod
    def spawn(cls, world) -> "Player":
        x = max(PLAYER_WIDTH + 4, world.width * 0.5 - PLAYER_WIDTH * 0.5)
        y = max(4.0, world.height * 0.35 - PLAYER_HEIGHT)
        return cls(x=x, y=y)

    def update(
        self,
        world,
        keys: Sequence[bool] | None,
        mouse_pos: tuple[int, int],
        window_size: tuple[int, int],
        dt: float,
        *,
        affect_world: bool = True,
    ) -> None:
        dt = max(1 / 240, min(dt, 1 / 30))
        self.aim_target.update(mouse_pos)

        move_axis = 0
        jump_pressed = False
        run_pressed = False
        if keys is not None:
            move_axis = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
            jump_pressed = bool(keys[pygame.K_w] or keys[pygame.K_UP] or keys[pygame.K_SPACE])
            run_pressed = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])

        max_speed = PLAYER_RUN_SPEED if run_pressed else PLAYER_WALK_SPEED
        acceleration = PLAYER_ACCELERATION if self.on_ground else PLAYER_AIR_ACCELERATION
        if move_axis:
            self.vx += move_axis * acceleration * dt
            self.vx = _clamp(self.vx, -max_speed, max_speed)
            self.facing = move_axis
        else:
            friction = PLAYER_FRICTION if self.on_ground else PLAYER_AIR_FRICTION
            drag = math.exp(-friction * dt)
            self.vx *= drag
            if abs(self.vx) < 0.05:
                self.vx = 0.0

        if jump_pressed and not self.jump_down and self.on_ground:
            self.vy = -PLAYER_JUMP_SPEED
            self.on_ground = False
        self.jump_down = jump_pressed

        gravity = PLAYER_GRAVITY * (0.72 if jump_pressed and self.vy < 0 else 1.0)
        self.vy = min(PLAYER_MAX_FALL_SPEED, self.vy + gravity * dt)

        self.on_ground = False
        self._move_axis(world, self.vx * dt, 0)
        self._move_axis(world, self.vy * dt, 1)
        self._keep_in_world(world)
        if affect_world:
            self._displace_body_material(world)
        if not self.on_ground:
            self.on_ground = self._has_ground(world)
        if affect_world:
            self._wake_nearby_material(world)

        speed = abs(self.vx)
        if self.on_ground and speed > 0.2:
            self.step_cycle += dt * speed * 0.32
        else:
            self.step_cycle *= math.exp(-8.0 * dt)

    def interact(
        self,
        world,
        selected: Element,
        tool_mode: str,
        brush_radius: int,
        window_size: tuple[int, int],
        mouse_pos: tuple[int, int],
    ) -> None:
        self.using_tool = False
        target = self.tool_target(world, window_size, mouse_pos)
        if tool_mode == TOOL_VACUUM:
            world.vacuum_at_pixel(target, max(4, round(brush_radius * 1.85)), window_size)
            self.using_tool = True
            return
        if tool_mode == TOOL_SPAWN and selected == Element.FIRE_EXTINGUISHER:
            hand = self.hand_position(world, window_size, mouse_pos)
            spray_radius = max(3, round(brush_radius * 0.78))
            world.extinguisher_spray_at_pixels(_point(hand), target, spray_radius, window_size)
            self.using_tool = True
            return
        if tool_mode == TOOL_SPAWN and selected not in (Element.SLEDGE_HAMMER, Element.GRENADE):
            radius = max(1, round(brush_radius * PLAYER_USE_RADIUS_SCALE))
            world.paint_at_pixel(target, selected, radius, window_size)
            self.using_tool = True

    def release_interaction(self) -> None:
        self.using_tool = False

    def tool_target(self, world, window_size: tuple[int, int], mouse_pos: tuple[int, int]) -> tuple[int, int]:
        hand = self._hand_screen_position(world, window_size, pygame.Vector2(mouse_pos))
        target = pygame.Vector2(mouse_pos)
        aim = target - hand
        distance = aim.length()
        if distance > PLAYER_REACH:
            target = hand + aim.normalize() * PLAYER_REACH
        return _point(target)

    def hand_position(self, world, window_size: tuple[int, int], mouse_pos: tuple[int, int]) -> pygame.Vector2:
        return self._hand_screen_position(world, window_size, pygame.Vector2(mouse_pos))

    def draw(
        self,
        screen: pygame.Surface,
        world,
        mouse_pos: tuple[int, int],
        *,
        selected: Element | None = None,
        draw_tool: bool = True,
    ) -> None:
        scale_x = screen.get_width() / world.width
        scale_y = screen.get_height() / world.height
        scale = min(scale_x, scale_y)
        aim = pygame.Vector2(mouse_pos)
        body = _rect_from_world(self.x, self.y, PLAYER_WIDTH, PLAYER_HEIGHT, scale_x, scale_y)
        if body.height <= 2:
            return

        body_mid = pygame.Vector2(body.centerx, body.centery)
        aim_delta = aim - body_mid
        if aim_delta.length_squared() > 9:
            self.facing = 1 if aim_delta.x >= 0 else -1

        shadow = pygame.Rect(body.x - round(1.3 * scale), body.bottom - round(1.1 * scale), body.width + round(2.6 * scale), max(2, round(1.1 * scale)))
        pygame.draw.ellipse(screen, (0, 0, 0, 92), shadow)

        head_rect = pygame.Rect(
            body.centerx - round(4.3 * scale),
            body.y - round(0.2 * scale),
            round(8.8 * scale),
            round(8.8 * scale),
        )
        neck = pygame.Rect(body.centerx - round(1.8 * scale), head_rect.bottom - 1, round(3.6 * scale), round(2.5 * scale))
        torso = pygame.Rect(body.centerx - round(4.8 * scale), head_rect.bottom + round(2.4 * scale), round(9.6 * scale), round(17.8 * scale))

        stride = math.sin(self.step_cycle) * 2.1 * scale
        hip_y = torso.bottom - round(0.4 * scale)
        foot_y = body.bottom - round(1.0 * scale)
        leg_a_top = pygame.Vector2(body.centerx - 2.0 * scale, hip_y)
        leg_b_top = pygame.Vector2(body.centerx + 2.0 * scale, hip_y)
        leg_a_foot = pygame.Vector2(body.centerx - 2.0 * scale + stride, foot_y)
        leg_b_foot = pygame.Vector2(body.centerx + 2.0 * scale - stride, foot_y)

        self._draw_limb(screen, leg_a_top, leg_a_foot, max(5, round(2.7 * scale)), (176, 177, 185), (218, 219, 225), (127, 130, 138))
        self._draw_limb(screen, leg_b_top, leg_b_foot, max(5, round(2.7 * scale)), (162, 163, 171), (205, 207, 214), (116, 119, 127))

        pygame.draw.rect(screen, (77, 77, 84), neck)
        self._draw_panel_rect(screen, torso, (184, 185, 193), (222, 223, 229), (132, 135, 143))
        vest_shadow = pygame.Rect(torso.x + round(1.2 * scale), torso.y + round(2.0 * scale), max(2, round(2.1 * scale)), torso.height - round(4.2 * scale))
        pygame.draw.rect(screen, (144, 146, 154), vest_shadow)
        pygame.draw.line(screen, (221, 222, 228), (torso.x + 2, torso.y + 2), (torso.right - 2, torso.y + 2), max(1, round(scale * 0.35)))

        shoulder = self._arm_anchor_screen_position(world, screen.get_size())
        hand = self._hand_screen_position(world, screen.get_size(), aim)
        elbow = shoulder.lerp(hand, 0.48)
        elbow.y += 5.2 * scale
        pygame.draw.circle(screen, (80, 81, 88), _point(shoulder + pygame.Vector2(1, 2)), max(3, round(1.8 * scale)))
        pygame.draw.circle(screen, (191, 192, 199), _point(shoulder), max(3, round(1.7 * scale)))
        self._draw_limb(screen, shoulder, elbow, max(5, round(2.45 * scale)), (169, 170, 178), (213, 214, 221), (124, 127, 135))
        self._draw_limb(screen, elbow, hand, max(5, round(2.35 * scale)), (186, 187, 195), (226, 227, 233), (137, 140, 148))
        pygame.draw.circle(screen, (218, 219, 225), _point(hand), max(3, round(1.65 * scale)))
        if draw_tool:
            self._draw_tool(screen, hand, aim, scale, selected)

        self._draw_head(screen, head_rect, aim, scale)

        if self.using_tool:
            target = pygame.Vector2(self.tool_target(world, screen.get_size(), mouse_pos))
            beam = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            if selected == Element.FIRE_EXTINGUISHER:
                self._draw_extinguisher_spray(beam, hand, target, scale)
            else:
                pygame.draw.line(beam, (220, 230, 229, 44), _point(hand), _point(target), max(1, round(scale * 0.5)))
                pygame.draw.circle(beam, (220, 230, 229, 54), _point(target), max(4, round(2.0 * scale)), width=1)
            screen.blit(beam, (0, 0))

    def _move_axis(self, world, amount: float, axis: int) -> None:
        if amount == 0:
            return
        remaining = amount
        while abs(remaining) > 0.0001:
            step = _clamp(remaining, -0.45, 0.45)
            if axis == 0:
                self.x += step
            else:
                self.y += step

            if self._collides(world, axis, step):
                if axis == 0:
                    self.x -= step
                    self.vx = 0.0
                else:
                    self.y -= step
                    if step > 0:
                        self.on_ground = True
                    self.vy = 0.0
                break
            remaining -= step

    def _collides(self, world, axis: int, step: float) -> bool:
        if axis == 0:
            return self._collides_horizontal(world, step)
        return self._collides_vertical(world, step)

    def _collides_horizontal(self, world, step: float) -> bool:
        probe_x = math.floor(self.x + PLAYER_WIDTH - PLAYER_SKIN) if step > 0 else math.floor(self.x + PLAYER_SKIN)
        top = math.floor(self.y + 1.0)
        bottom = math.floor(self.y + PLAYER_HEIGHT - 1.0)
        for y in range(top, bottom + 1):
            if self._hard_block_at(world, probe_x, y):
                return True
        return False

    def _collides_vertical(self, world, step: float) -> bool:
        left = math.floor(self.x + 1.0)
        right = math.floor(self.x + PLAYER_WIDTH - 1.0)
        probe_y = math.floor(self.y + PLAYER_HEIGHT - PLAYER_SKIN) if step > 0 else math.floor(self.y + PLAYER_SKIN)
        for x in range(left, right + 1):
            if step > 0:
                if self._support_at(world, x, probe_y):
                    return True
            elif self._hard_block_at(world, x, probe_y):
                return True
        return False

    def _hard_block_at(self, world, x: int, y: int) -> bool:
        if x < 0 or x >= world.width:
            return True
        if y >= world.height:
            return True
        if y < 0:
            return False
        if world.is_block_cell(x, y):
            return True
        element = world.cells[world.index(x, y)]
        return element in SOLIDS

    def _support_at(self, world, x: int, y: int) -> bool:
        if self._hard_block_at(world, x, y):
            return True
        if y < 0 or not (0 <= x < world.width and y < world.height):
            return False
        return world.cells[world.index(x, y)] in POWDERS

    def _has_ground(self, world) -> bool:
        y = math.floor(self.y + PLAYER_HEIGHT + 0.08)
        left = math.floor(self.x + 1.0)
        right = math.floor(self.x + PLAYER_WIDTH - 1.0)
        return any(self._support_at(world, x, y) for x in range(left, right + 1))

    def _keep_in_world(self, world) -> None:
        if self.x < 0:
            self.x = 0
            self.vx = 0
        elif self.x + PLAYER_WIDTH > world.width:
            self.x = world.width - PLAYER_WIDTH
            self.vx = 0
        if self.y + PLAYER_HEIGHT > world.height:
            self.y = world.height - PLAYER_HEIGHT
            self.vy = 0
            self.on_ground = True
        elif self.y < -PLAYER_HEIGHT:
            self.y = 0
            self.vy = 0

    def _displace_body_material(self, world) -> None:
        left = max(0, math.floor(self.x + 0.5))
        right = min(world.width - 1, math.floor(self.x + PLAYER_WIDTH - 0.5))
        top = max(0, math.floor(self.y + 0.2))
        bottom = min(world.height - 1, math.floor(self.y + PLAYER_HEIGHT - 0.2))
        for y in range(top, bottom + 1):
            for x in range(left, right + 1):
                if world.is_block_cell(x, y):
                    continue
                index = world.index(x, y)
                element = world.cells[index]
                if element == Element.EMPTY:
                    continue
                if element in SOLIDS:
                    continue
                target = self._escape_index(world, x, y)
                if target is None:
                    world.set_cell_index(index, Element.EMPTY)
                else:
                    world.move(index, target)

    def _wake_nearby_material(self, world) -> None:
        if hasattr(world, "wake_area"):
            world.wake_area(
                math.floor(self.x - 3),
                math.floor(self.y - 3),
                math.ceil(self.x + PLAYER_WIDTH + 3),
                math.ceil(self.y + PLAYER_HEIGHT + 3),
            )

    def _escape_index(self, world, x: int, y: int) -> int | None:
        center_x = self.x + PLAYER_WIDTH * 0.5
        center_y = self.y + PLAYER_HEIGHT * 0.5
        direction_x = -1 if x < center_x else 1
        direction_y = -1 if y < center_y else 1
        candidates = (
            (x + direction_x, y),
            (x, y + direction_y),
            (x + direction_x, y + direction_y),
            (x - direction_x, y),
            (x, y - direction_y),
        )
        for candidate_x, candidate_y in candidates:
            if self._free_cell(world, candidate_x, candidate_y):
                return world.index(candidate_x, candidate_y)
        for radius in range(2, 7):
            for dy in range(-radius, radius + 1):
                for dx in (-radius, radius):
                    candidate_x = x + dx
                    candidate_y = y + dy
                    if self._free_cell(world, candidate_x, candidate_y):
                        return world.index(candidate_x, candidate_y)
            for dx in range(-radius + 1, radius):
                for dy in (-radius, radius):
                    candidate_x = x + dx
                    candidate_y = y + dy
                    if self._free_cell(world, candidate_x, candidate_y):
                        return world.index(candidate_x, candidate_y)
        return None

    def _free_cell(self, world, x: int, y: int) -> bool:
        if not world.in_bounds(x, y) or world.is_block_cell(x, y):
            return False
        return world.cells[world.index(x, y)] == Element.EMPTY

    def _hand_screen_position(self, world, window_size: tuple[int, int], aim: pygame.Vector2) -> pygame.Vector2:
        scale_x = window_size[0] / world.width
        scale_y = window_size[1] / world.height
        shoulder = self._arm_anchor_screen_position(world, window_size)
        direction = aim - shoulder
        if direction.length_squared() < 4:
            direction = pygame.Vector2(self.facing, 0)
        else:
            direction = direction.normalize()
        reach = min(PLAYER_REACH * 0.52, 13.4 * min(scale_x, scale_y))
        return shoulder + direction * reach

    def _arm_anchor_screen_position(self, world, window_size: tuple[int, int]) -> pygame.Vector2:
        scale_x = window_size[0] / world.width
        scale_y = window_size[1] / world.height
        body_center = pygame.Vector2((self.x + PLAYER_WIDTH * 0.5) * scale_x, (self.y + PLAYER_HEIGHT * 0.43) * scale_y)
        return body_center + pygame.Vector2(
            self.facing * (PLAYER_WIDTH * 0.5 + PLAYER_ARM_GAP) * scale_x,
            -2.4 * scale_y,
        )

    def _draw_head(self, screen: pygame.Surface, rect: pygame.Rect, aim: pygame.Vector2, scale: float) -> None:
        self._draw_panel_rect(screen, rect, (192, 193, 201), (232, 233, 238), (142, 145, 153))
        direction = aim - pygame.Vector2(rect.center)
        facing = 1 if direction.x >= 0 else -1
        eye = pygame.Rect(
            rect.centerx + facing * round(1.7 * scale),
            rect.y + round(3.0 * scale),
            max(2, round(1.8 * scale)),
            max(2, round(1.8 * scale)),
        )
        pygame.draw.rect(screen, (134, 136, 145), eye)
        pygame.draw.line(screen, (224, 225, 231), (rect.x + 2, rect.y + 2), (rect.right - 2, rect.y + 2), max(1, round(scale * 0.35)))

    def _draw_panel_rect(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        fill: tuple[int, int, int],
        light: tuple[int, int, int],
        dark: tuple[int, int, int],
    ) -> None:
        shadow = rect.move(max(1, rect.width // 12), max(1, rect.height // 14))
        pygame.draw.rect(screen, (76, 77, 84), shadow)
        pygame.draw.rect(screen, fill, rect)
        pygame.draw.rect(screen, light, (rect.x, rect.y, rect.width, max(1, rect.height // 7)))
        pygame.draw.rect(screen, dark, (rect.right - max(2, rect.width // 8), rect.y + max(2, rect.height // 5), max(2, rect.width // 8), rect.height - max(3, rect.height // 4)))

    def _draw_limb(
        self,
        screen: pygame.Surface,
        start: pygame.Vector2,
        end: pygame.Vector2,
        width: int,
        fill: tuple[int, int, int],
        light: tuple[int, int, int],
        dark: tuple[int, int, int],
    ) -> None:
        direction = end - start
        if direction.length_squared() < 1:
            return
        normal = pygame.Vector2(-direction.y, direction.x).normalize()
        half = width * 0.5
        corners = (
            start - normal * half,
            start + normal * half,
            end + normal * half,
            end - normal * half,
        )
        pygame.draw.polygon(screen, (65, 66, 72), tuple(_point(point + pygame.Vector2(1, 2)) for point in corners))
        pygame.draw.polygon(screen, fill, tuple(_point(point) for point in corners))
        pygame.draw.line(screen, light, _point(start - normal * (half - 1)), _point(end - normal * (half - 1)), max(1, width // 5))
        pygame.draw.line(screen, dark, _point(start + normal * (half - 1)), _point(end + normal * (half - 1)), max(1, width // 5))

    def _draw_tool(
        self,
        screen: pygame.Surface,
        hand: pygame.Vector2,
        aim: pygame.Vector2,
        scale: float,
        selected: Element | None,
    ) -> None:
        if selected == Element.FIRE_EXTINGUISHER:
            self._draw_fire_extinguisher(screen, hand, aim, scale)
            return

        direction = aim - hand
        if direction.length_squared() < 1:
            direction = pygame.Vector2(self.facing, 0)
        else:
            direction = direction.normalize()
        normal = pygame.Vector2(-direction.y, direction.x)
        length = max(15, round(5.4 * scale))
        thickness = max(5, round(1.55 * scale))
        muzzle = hand + direction * length
        corners = (
            hand - normal * thickness * 0.55 - direction * 1.0,
            hand + normal * thickness * 0.55 - direction * 1.0,
            muzzle + normal * thickness * 0.42,
            muzzle - normal * thickness * 0.42,
        )
        pygame.draw.polygon(screen, (16, 17, 23), tuple(_point(point + pygame.Vector2(1, 2)) for point in corners))
        pygame.draw.polygon(screen, (42, 45, 54), tuple(_point(point) for point in corners))
        pygame.draw.line(screen, (85, 88, 99), _point(hand + normal * thickness * 0.22), _point(muzzle + normal * thickness * 0.14), max(1, round(scale * 0.35)))
        grip = hand - direction * max(2, 1.0 * scale) + normal * max(3, 1.8 * scale)
        grip_end = grip + normal * max(7, 2.4 * scale)
        pygame.draw.line(screen, (24, 25, 30), _point(grip), _point(grip_end), max(3, round(1.2 * scale)))

    def _draw_fire_extinguisher(self, screen: pygame.Surface, hand: pygame.Vector2, aim: pygame.Vector2, scale: float) -> None:
        direction = aim - hand
        if direction.length_squared() < 1:
            direction = pygame.Vector2(self.facing, 0)
        else:
            direction = direction.normalize()

        nozzle = hand + direction * max(12, 4.6 * scale)
        body_w = max(6, round(2.7 * scale))
        body_h = max(13, round(6.2 * scale))
        body = pygame.Rect(0, 0, body_w, body_h)
        body.center = _point(hand + pygame.Vector2(-direction.x * 1.7 * scale, 5.0 * scale))
        pygame.draw.rect(screen, (33, 12, 14), body.move(1, 2), border_radius=max(2, body_w // 2))
        pygame.draw.rect(screen, (174, 28, 31), body, border_radius=max(2, body_w // 2))
        pygame.draw.rect(screen, (229, 63, 58), (body.x + 1, body.y + 2, max(1, body.width // 3), body.height - 4), border_radius=max(1, body_w // 4))
        pygame.draw.rect(screen, (116, 16, 21), (body.right - max(2, body.width // 4), body.y + 3, max(2, body.width // 4), body.height - 5), border_radius=max(1, body_w // 5))

        collar = pygame.Rect(0, 0, max(4, round(1.7 * scale)), max(3, round(1.1 * scale)))
        collar.midbottom = (body.centerx, body.y + 2)
        pygame.draw.rect(screen, (195, 200, 198), collar)
        pygame.draw.line(screen, (35, 36, 38), _point(hand), _point(nozzle), max(2, round(0.75 * scale)))
        pygame.draw.line(screen, (202, 205, 203), _point(hand - direction * 1.5), _point(nozzle), max(1, round(0.35 * scale)))
        pygame.draw.line(screen, (24, 24, 27), _point(nozzle - direction * max(3, 1.1 * scale)), _point(nozzle + direction * max(4, 1.6 * scale)), max(3, round(0.8 * scale)))
        pygame.draw.circle(screen, (232, 235, 232), _point(hand + pygame.Vector2(0, -1.5 * scale)), max(2, round(0.95 * scale)))

    def _draw_extinguisher_spray(
        self,
        screen: pygame.Surface,
        hand: pygame.Vector2,
        target: pygame.Vector2,
        scale: float,
    ) -> None:
        direction = target - hand
        length = direction.length()
        if length < 1:
            return
        direction /= length
        normal = pygame.Vector2(-direction.y, direction.x)
        reach = min(length, max(30, 37 * scale))
        start = hand + direction * max(9, 3.4 * scale)
        end = hand + direction * reach
        width = max(12, 5.0 * scale)
        points = (
            _point(start + normal * max(2, 0.8 * scale)),
            _point(end + normal * width),
            _point(end - normal * width),
            _point(start - normal * max(2, 0.8 * scale)),
        )
        pygame.draw.polygon(screen, (210, 232, 232, 34), points)
        pygame.draw.line(screen, (231, 243, 242, 126), _point(start), _point(end), max(2, round(0.72 * scale)))
        for index, offset in enumerate((-0.72, -0.38, 0.0, 0.35, 0.68)):
            local_end = start + direction * (reach * (0.62 + index * 0.055)) + normal * width * offset
            pygame.draw.line(screen, (236, 246, 244, 70), _point(start), _point(local_end), max(1, round(0.45 * scale)))
        for index in range(5):
            t = 0.28 + index * 0.14
            puff_center = start + direction * reach * t + normal * math.sin(index * 1.9 + pygame.time.get_ticks() * 0.009) * width * 0.42
            pygame.draw.circle(screen, (224, 241, 240, 52), _point(puff_center), max(3, round((1.0 + t) * scale)), width=1)
