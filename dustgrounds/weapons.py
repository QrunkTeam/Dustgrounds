from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygame

from .elements import Element

if TYPE_CHECKING:
    from .world import World


HAMMER_LENGTH = 118
HAMMER_HEAD_LENGTH = 52
HAMMER_HEAD_THICKNESS = 24
HAMMER_IMPACT_COOLDOWN = 0.055
HAMMER_MIN_IMPACT_SPEED = 260

GRENADE_RADIUS = 8
GRENADE_GRAVITY = 1180
GRENADE_FUSE = 2.45
GRENADE_MAX_CHARGE = 1.2
GRENADE_MIN_THROW_SPEED = 430
GRENADE_MAX_THROW_SPEED = 980
GRENADE_BLAST_RADIUS = 23


def _angle_delta(target: float, current: float) -> float:
    return (target - current + math.pi) % (math.tau) - math.pi


def _point(x: float, y: float) -> tuple[int, int]:
    return round(x), round(y)


@dataclass
class SledgeHammerController:
    grip: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    last_grip: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    head: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    last_head: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    angle: float = 0.95
    angular_velocity: float = 0.0
    active: bool = False
    visible: bool = False
    swing_time: float = 0.0
    impact_cooldown: float = 0.0
    last_aim: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    trail: list[tuple[pygame.Vector2, pygame.Vector2]] = field(default_factory=list)

    def begin(self, mouse_pos: tuple[int, int]) -> None:
        self.active = True
        self.visible = True
        self.swing_time = 0.0
        self.grip.update(mouse_pos)
        self.last_grip.update(mouse_pos)
        self.last_aim.update(mouse_pos)
        self._update_head(reset_velocity=True)
        self.trail.clear()

    def begin_held(self, grip_pos: pygame.Vector2, aim_pos: tuple[int, int]) -> None:
        self.active = True
        self.visible = True
        self.swing_time = 0.0
        self.grip.update(grip_pos)
        self.last_grip.update(grip_pos)
        self.last_aim.update(aim_pos)
        if self.head.length_squared() == 0:
            self.angle = self._aim_angle(pygame.Vector2(aim_pos))
            self._update_head(reset_velocity=True)
        self.trail.clear()

    def release(self) -> None:
        self.active = False
        self.angular_velocity *= 0.28

    def hide(self) -> None:
        self.active = False
        self.visible = False
        self.trail.clear()

    def update(
        self,
        mouse_pos: tuple[int, int],
        dt: float,
        world: "World",
        window_size: tuple[int, int],
        *,
        holding: bool,
    ) -> None:
        dt = max(1 / 240, min(dt, 1 / 30))
        if holding and not self.active:
            self.begin(mouse_pos)
        elif not holding and self.active:
            self.release()

        self.visible = True
        previous_head = self.head.copy()
        previous_grip = self.grip.copy()
        previous_angle = self.angle
        self.last_grip.update(previous_grip)
        self.grip.update(mouse_pos)
        mouse_delta = self.grip - previous_grip
        mouse_speed = mouse_delta.length() / dt

        if self.active:
            self.swing_time += dt
            if mouse_speed > 45:
                target_angle = math.atan2(-mouse_delta.y, -mouse_delta.x)
            else:
                target_angle = math.pi / 2

            follow = 7.0 + min(14.0, mouse_speed / 90)
            gravity = _angle_delta(math.pi / 2, self.angle) * 1.9
            torque = _angle_delta(target_angle, self.angle) * follow + gravity
            tangent = pygame.Vector2(-math.sin(self.angle), math.cos(self.angle))
            wrist_drive = mouse_delta.dot(tangent) * 0.018
            self.angular_velocity += torque * dt + wrist_drive
            self.angular_velocity *= math.exp(-2.15 * dt)
            self.angular_velocity = max(-18.0, min(18.0, self.angular_velocity))
            self.angle += self.angular_velocity * dt
        else:
            idle_target = 0.95
            self.angular_velocity += _angle_delta(idle_target, self.angle) * 9.0 * dt
            self.angular_velocity *= math.exp(-7.0 * dt)
            self.angle += self.angular_velocity * dt

        self._update_head(reset_velocity=False)
        head_velocity = (self.head - previous_head) / dt
        head_speed = head_velocity.length()
        self.impact_cooldown = max(0.0, self.impact_cooldown - dt)
        material_result = self._apply_head_item_physics(previous_head, previous_angle, head_velocity, world, window_size)
        if self.active and material_result is not None and material_result.drag > 0:
            self.angular_velocity *= math.exp(-min(8.0, material_result.drag) * 0.018)

        if self.active and self.swing_time > 0.05 and self.impact_cooldown <= 0 and head_speed > HAMMER_MIN_IMPACT_SPEED:
            impact_point = self._impact_sample(previous_head, self.head, head_velocity, world, window_size)
            hit = False
            if impact_point is not None:
                hit = world.hammer_strike_at_pixel(
                    impact_point,
                    (head_velocity.x, head_velocity.y),
                    max(3, round(head_speed / 520)),
                    window_size,
                )
            if hit:
                self.angular_velocity *= -0.24
                self.impact_cooldown = HAMMER_IMPACT_COOLDOWN

        if self._head_contact(world, window_size) is not None:
            self._resolve_head_collision(previous_angle, world, window_size)

        if (self.head - previous_head).length_squared() > 16:
            self.trail.append((previous_head, self.head.copy()))
            self.trail = self.trail[-7:]

        self.last_head.update(previous_head)

    def update_held(
        self,
        grip_pos: pygame.Vector2,
        aim_pos: tuple[int, int],
        dt: float,
        world: "World",
        window_size: tuple[int, int],
        *,
        holding: bool,
    ) -> None:
        dt = max(1 / 240, min(dt, 1 / 30))
        if holding and not self.active:
            self.begin_held(grip_pos, aim_pos)
        elif not holding and self.active:
            self.release()

        if not self.visible:
            self.visible = True
            self.grip.update(grip_pos)
            self.last_grip.update(grip_pos)
            self.last_aim.update(aim_pos)
            self.angle = self._aim_angle(pygame.Vector2(aim_pos)) + 0.45
            self._update_head(reset_velocity=True)

        previous_head = self.head.copy()
        previous_grip = self.grip.copy()
        previous_angle = self.angle
        previous_aim = self.last_aim.copy()
        aim = pygame.Vector2(aim_pos)
        self.last_grip.update(previous_grip)
        self.grip.update(grip_pos)
        self.last_aim.update(aim)

        grip_delta = self.grip - previous_grip
        aim_delta = aim - previous_aim
        control_speed = aim_delta.length() / dt
        aim_angle = self._aim_angle(aim)

        if self.active:
            self.swing_time += dt
            target_angle = aim_angle
            if control_speed > 80:
                target_angle = math.atan2(aim_delta.y, aim_delta.x)
            follow = 8.0 + min(16.0, control_speed / 75)
            gravity = _angle_delta(math.pi / 2, self.angle) * 1.35
            torque = _angle_delta(target_angle, self.angle) * follow + gravity
            tangent = pygame.Vector2(-math.sin(self.angle), math.cos(self.angle))
            wrist_drive = (aim_delta + grip_delta * 1.6).dot(tangent) * 0.025
            self.angular_velocity += torque * dt + wrist_drive
            self.angular_velocity *= math.exp(-1.9 * dt)
            self.angular_velocity = max(-22.0, min(22.0, self.angular_velocity))
            self.angle += self.angular_velocity * dt
        else:
            idle_target = aim_angle + 0.42
            self.angular_velocity += _angle_delta(idle_target, self.angle) * 10.5 * dt
            self.angular_velocity *= math.exp(-7.5 * dt)
            self.angle += self.angular_velocity * dt

        self._update_head(reset_velocity=False)
        head_velocity = (self.head - previous_head) / dt
        head_speed = head_velocity.length()
        self.impact_cooldown = max(0.0, self.impact_cooldown - dt)
        material_result = self._apply_head_item_physics(previous_head, previous_angle, head_velocity, world, window_size)
        if self.active and material_result is not None and material_result.drag > 0:
            self.angular_velocity *= math.exp(-min(8.0, material_result.drag) * 0.018)

        if self.active and self.swing_time > 0.04 and self.impact_cooldown <= 0 and head_speed > HAMMER_MIN_IMPACT_SPEED:
            impact_point = self._impact_sample(previous_head, self.head, head_velocity, world, window_size)
            hit = False
            if impact_point is not None:
                hit = world.hammer_strike_at_pixel(
                    impact_point,
                    (head_velocity.x, head_velocity.y),
                    max(3, round(head_speed / 520)),
                    window_size,
                )
            if hit:
                self.angular_velocity *= -0.22
                self.impact_cooldown = HAMMER_IMPACT_COOLDOWN

        if self._head_contact(world, window_size) is not None:
            self._resolve_head_collision(previous_angle, world, window_size)

        if (self.head - previous_head).length_squared() > 16:
            self.trail.append((previous_head, self.head.copy()))
            self.trail = self.trail[-7:]

        self.last_head.update(previous_head)

    def _aim_angle(self, aim: pygame.Vector2) -> float:
        direction = aim - self.grip
        if direction.length_squared() < 1:
            return self.angle
        return math.atan2(direction.y, direction.x)

    def draw(self, screen: pygame.Surface) -> None:
        if not self.visible:
            return

        if self.trail:
            trail_surface = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            for index, (start, end) in enumerate(self.trail):
                alpha = 28 + index * 8
                color = (190, 198, 196, alpha)
                pygame.draw.line(trail_surface, color, _point(start.x, start.y), _point(end.x, end.y), 3)
            screen.blit(trail_surface, (0, 0))

        direction = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        normal = pygame.Vector2(-direction.y, direction.x)
        handle_start = self.grip + direction * 8
        handle_end = self.head - direction * 18

        pygame.draw.line(screen, (32, 20, 12), _point(handle_start.x + 2, handle_start.y + 3), _point(handle_end.x + 2, handle_end.y + 3), 9)
        pygame.draw.line(screen, (116, 74, 39), _point(handle_start.x, handle_start.y), _point(handle_end.x, handle_end.y), 8)
        pygame.draw.line(screen, (190, 139, 80), _point(handle_start.x, handle_start.y), _point(handle_end.x, handle_end.y), 3)

        for offset in (18, 28, 38):
            band = self.grip + direction * offset
            pygame.draw.line(
                screen,
                (45, 30, 20),
                _point((band - normal * 5).x, (band - normal * 5).y),
                _point((band + normal * 5).x, (band + normal * 5).y),
                2,
            )

        pygame.draw.circle(screen, (18, 18, 18), _point(self.grip.x, self.grip.y), 7)
        pygame.draw.circle(screen, (62, 45, 30), _point(self.grip.x, self.grip.y), 5)

        head_half = HAMMER_HEAD_LENGTH * 0.5
        thick_half = HAMMER_HEAD_THICKNESS * 0.5
        corners = (
            self.head - normal * head_half - direction * thick_half,
            self.head + normal * head_half - direction * thick_half,
            self.head + normal * head_half + direction * thick_half,
            self.head - normal * head_half + direction * thick_half,
        )
        shadow = tuple(_point(point.x + 3, point.y + 4) for point in corners)
        pygame.draw.polygon(screen, (0, 0, 0), shadow)
        pygame.draw.polygon(screen, (78, 86, 88), tuple(_point(point.x, point.y) for point in corners))
        pygame.draw.polygon(screen, (22, 24, 25), tuple(_point(point.x, point.y) for point in corners), width=2)

        highlight_a = self.head - normal * (head_half - 7) - direction * (thick_half - 5)
        highlight_b = self.head + normal * (head_half - 7) - direction * (thick_half - 5)
        pygame.draw.line(screen, (154, 164, 164), _point(highlight_a.x, highlight_a.y), _point(highlight_b.x, highlight_b.y), 2)

        face_a = self.head - normal * head_half
        face_b = self.head + normal * head_half
        pygame.draw.circle(screen, (45, 50, 51), _point(face_a.x, face_a.y), 8)
        pygame.draw.circle(screen, (45, 50, 51), _point(face_b.x, face_b.y), 8)
        pygame.draw.circle(screen, (122, 130, 130), _point(face_a.x - direction.x * 2, face_a.y - direction.y * 2), 4)
        pygame.draw.circle(screen, (122, 130, 130), _point(face_b.x - direction.x * 2, face_b.y - direction.y * 2), 4)

    def _update_head(self, *, reset_velocity: bool) -> None:
        self.head = self.grip + pygame.Vector2(math.cos(self.angle), math.sin(self.angle)) * HAMMER_LENGTH
        if reset_velocity:
            self.last_head.update(self.head)

    def _head_segment(self, head: pygame.Vector2, angle: float) -> tuple[pygame.Vector2, pygame.Vector2]:
        normal = pygame.Vector2(-math.sin(angle), math.cos(angle))
        return head - normal * (HAMMER_HEAD_LENGTH * 0.5), head + normal * (HAMMER_HEAD_LENGTH * 0.5)

    def _apply_head_item_physics(
        self,
        previous_head: pygame.Vector2,
        previous_angle: float,
        head_velocity: pygame.Vector2,
        world: "World",
        window_size: tuple[int, int],
    ):
        speed = head_velocity.length()
        if speed < 28:
            return None
        start, end = self._head_segment(self.head, self.angle)
        previous_start, previous_end = self._head_segment(previous_head, previous_angle)
        radius = world.screen_radius_to_cells(HAMMER_HEAD_THICKNESS * 0.52, window_size)
        return world.apply_item_segment_physics_at_pixel(
            _point(start.x, start.y),
            _point(end.x, end.y),
            (head_velocity.x, head_velocity.y),
            radius,
            window_size,
            Element.SLEDGE_HAMMER,
            previous_start=_point(previous_start.x, previous_start.y),
            previous_end=_point(previous_end.x, previous_end.y),
            damage_blocks=False,
            damage_scale=max(0.18, min(1.45, speed / 780)),
        )

    def _impact_sample(
        self,
        previous_head: pygame.Vector2,
        current_head: pygame.Vector2,
        head_velocity: pygame.Vector2,
        world: "World",
        window_size: tuple[int, int],
    ) -> tuple[int, int] | None:
        travel = current_head - previous_head
        speed = head_velocity.length()
        if speed <= 0:
            return None

        travel_distance = travel.length()
        velocity_dir = head_velocity.normalize()
        direction = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        normal = pygame.Vector2(-direction.y, direction.x)
        contact_radius = max(2, min(6, round(speed / 650)))
        leading_offset = velocity_dir * (HAMMER_HEAD_THICKNESS * 0.5)

        sweep_steps = max(2, min(10, math.ceil(travel_distance / 12)))
        offsets = (
            -HAMMER_HEAD_LENGTH * 0.50,
            -HAMMER_HEAD_LENGTH * 0.32,
            -HAMMER_HEAD_LENGTH * 0.16,
            0.0,
            HAMMER_HEAD_LENGTH * 0.16,
            HAMMER_HEAD_LENGTH * 0.32,
            HAMMER_HEAD_LENGTH * 0.50,
        )

        # Check the leading face first, then the centerline as a fallback for glancing hits.
        for face_offset in (leading_offset, pygame.Vector2(0, 0)):
            for step in range(sweep_steps + 1):
                t = 1.0 - step / sweep_steps
                center = previous_head.lerp(current_head, t)
                for offset in offsets:
                    sample = center + normal * offset + face_offset
                    point = _point(sample.x, sample.y)
                    if world.item_contact_at_pixel(point, contact_radius, window_size, hard_only=True, include_powders=False):
                        return point
        return None

    def _head_contact(self, world: "World", window_size: tuple[int, int]) -> tuple[int, int] | None:
        direction = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))
        normal = pygame.Vector2(-direction.y, direction.x)
        length_offsets = (
            -HAMMER_HEAD_LENGTH * 0.50,
            -HAMMER_HEAD_LENGTH * 0.35,
            -HAMMER_HEAD_LENGTH * 0.18,
            0.0,
            HAMMER_HEAD_LENGTH * 0.18,
            HAMMER_HEAD_LENGTH * 0.35,
            HAMMER_HEAD_LENGTH * 0.50,
        )
        thickness_offsets = (
            -HAMMER_HEAD_THICKNESS * 0.50,
            -HAMMER_HEAD_THICKNESS * 0.25,
            0.0,
            HAMMER_HEAD_THICKNESS * 0.25,
            HAMMER_HEAD_THICKNESS * 0.50,
        )
        for length_offset in length_offsets:
            for thickness_offset in thickness_offsets:
                sample = self.head + normal * length_offset + direction * thickness_offset
                point = _point(sample.x, sample.y)
                if world.item_contact_at_pixel(point, 2, window_size, hard_only=True, include_powders=False):
                    return point
        return None

    def _resolve_head_collision(
        self,
        previous_angle: float,
        world: "World",
        window_size: tuple[int, int],
    ) -> bool:
        if self._head_contact(world, window_size) is None:
            return False

        current_angle = self.angle
        swing_delta = _angle_delta(current_angle, previous_angle)
        self.angle = previous_angle
        self._update_head(reset_velocity=False)
        if self._head_contact(world, window_size) is None:
            safe_t = 0.0
            blocked_t = 1.0
            for _ in range(9):
                mid_t = (safe_t + blocked_t) * 0.5
                self.angle = previous_angle + swing_delta * mid_t
                self._update_head(reset_velocity=False)
                if self._head_contact(world, window_size) is None:
                    safe_t = mid_t
                else:
                    blocked_t = mid_t
            self.angle = previous_angle + swing_delta * max(0.0, safe_t - 0.015)
            self._update_head(reset_velocity=False)
            self.angular_velocity *= -0.32
            return True

        # If the grip moved so far that the previous angle is also blocked, search nearby
        # angles so the head visibly pops out instead of remaining buried in the wall.
        for step in range(1, 18):
            for sign in (-1, 1):
                self.angle = current_angle + sign * step * 0.055
                self._update_head(reset_velocity=False)
                if self._head_contact(world, window_size) is None:
                    self.angular_velocity *= -0.22
                    return True

        self.angle = previous_angle
        self._update_head(reset_velocity=False)
        self.angular_velocity *= -0.1
        return False


@dataclass
class GrenadeProjectile:
    pos: pygame.Vector2
    vel: pygame.Vector2
    fuse: float = GRENADE_FUSE
    rotation: float = 0.0
    spin: float = 0.0
    bounces: int = 0
    trail: list[pygame.Vector2] = field(default_factory=list)


@dataclass
class BlastParticle:
    pos: pygame.Vector2
    vel: pygame.Vector2
    color: tuple[int, int, int]
    radius: float
    ttl: float
    age: float = 0.0
    kind: str = "spark"
    gravity: float = 360.0
    drag: float = 1.75


@dataclass
class GrenadeBlastEffect:
    pos: pygame.Vector2
    particles: list[BlastParticle]
    age: float = 0.0
    ttl: float = 1.45


@dataclass
class GrenadeController:
    hand: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    aim: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(0, 0))
    charge_time: float = 0.0
    charging: bool = False
    held_visible: bool = False
    projectiles: list[GrenadeProjectile] = field(default_factory=list)
    effects: list[GrenadeBlastEffect] = field(default_factory=list)
    rng: random.Random = field(default_factory=random.Random)

    @property
    def active(self) -> bool:
        return self.held_visible or self.charging or bool(self.projectiles or self.effects)

    def update_held(
        self,
        hand_pos: pygame.Vector2,
        aim_pos: tuple[int, int],
        dt: float,
        *,
        charging: bool,
        visible: bool,
    ) -> None:
        self.hand.update(hand_pos)
        self.aim.update(aim_pos)
        self.held_visible = visible
        if charging and visible:
            self.charging = True
            self.charge_time = min(GRENADE_MAX_CHARGE, self.charge_time + max(0.0, dt))
        elif not self.charging:
            self.charge_time = 0.0

    def cancel_charge(self) -> None:
        self.charging = False
        self.charge_time = 0.0

    def release_throw(self, hand_pos: pygame.Vector2, aim_pos: tuple[int, int]) -> bool:
        if not self.charging or self.charge_time < 0.06:
            self.cancel_charge()
            return False

        self.hand.update(hand_pos)
        self.aim.update(aim_pos)
        direction = self.aim - self.hand
        if direction.length_squared() < 16:
            direction = pygame.Vector2(1, -0.25)
        else:
            direction = direction.normalize()

        charge = min(1.0, self.charge_time / GRENADE_MAX_CHARGE)
        speed = GRENADE_MIN_THROW_SPEED + (GRENADE_MAX_THROW_SPEED - GRENADE_MIN_THROW_SPEED) * charge
        velocity = direction * speed
        velocity.y -= 130 * charge
        start = self.hand + direction * (GRENADE_RADIUS + 5)
        self.projectiles.append(
            GrenadeProjectile(
                start,
                velocity,
                spin=self.rng.uniform(-9.5, 9.5) + velocity.x * 0.01,
            )
        )
        self.cancel_charge()
        self.held_visible = False
        return True

    def update_projectiles(self, dt: float, world: "World", window_size: tuple[int, int]) -> None:
        dt = max(1 / 240, min(dt, 1 / 30))
        for projectile in tuple(self.projectiles):
            projectile.fuse -= dt
            projectile.vel.y += GRENADE_GRAVITY * dt
            projectile.vel *= math.exp(-0.18 * dt)
            projectile.rotation += projectile.spin * dt

            travel = projectile.vel.length() * dt
            steps = max(1, min(14, math.ceil(travel / 7)))
            sub_dt = dt / steps
            for _ in range(steps):
                self._move_projectile_axis(projectile, world, window_size, projectile.vel.x * sub_dt, 0.0)
                self._move_projectile_axis(projectile, world, window_size, 0.0, projectile.vel.y * sub_dt)

            if not projectile.trail or projectile.pos.distance_squared_to(projectile.trail[-1]) > 9:
                projectile.trail.append(projectile.pos.copy())
                projectile.trail = projectile.trail[-12:]

            if projectile.fuse <= 0:
                self._explode(projectile, world, window_size)

        for effect in tuple(self.effects):
            effect.age += dt
            for particle in effect.particles:
                particle.age += dt
                particle.vel.y += particle.gravity * dt
                particle.vel *= math.exp(-particle.drag * dt)
                particle.pos += particle.vel * dt
            if effect.age >= effect.ttl:
                self.effects.remove(effect)

    def draw(self, screen: pygame.Surface) -> None:
        overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        for effect in self.effects:
            self._draw_blast_effect(overlay, effect)
        if self.effects:
            screen.blit(overlay, (0, 0))

        for projectile in self.projectiles:
            self._draw_projectile(screen, projectile)

        if self.held_visible:
            direction = self._aim_direction()
            self._draw_grenade(screen, self.hand + direction * 7, self.charge_time * 8.0)
            if self.charging:
                self._draw_throw_preview(screen)

    def _move_projectile_axis(
        self,
        projectile: GrenadeProjectile,
        world: "World",
        window_size: tuple[int, int],
        dx: float,
        dy: float,
    ) -> None:
        if dx == 0.0 and dy == 0.0:
            return
        previous = projectile.pos.copy()
        projectile.pos.x += dx
        projectile.pos.y += dy
        blocked = self._projectile_outside(projectile.pos, window_size)
        supported_by_granular_surface = (
            not blocked
            and dy > 0
            and projectile.vel.y >= -8
            and self._projectile_granular_support(projectile.pos, world, window_size)
        )
        if not blocked:
            if supported_by_granular_surface:
                blocked = True
            else:
                radius = world.screen_radius_to_cells(GRENADE_RADIUS * 0.95, window_size)
                result = world.apply_item_physics_at_pixel(
                    _point(projectile.pos.x, projectile.pos.y),
                    (projectile.vel.x, projectile.vel.y),
                    radius,
                    window_size,
                    Element.GRENADE,
                    previous_pos=_point(previous.x, previous.y),
                    damage_blocks=False,
                    damage_scale=0.72,
                )
                if result.drag > 0:
                    projectile.vel *= math.exp(-min(7.0, result.drag) * 0.012)
                blocked = result.hard_hit

        if not blocked and not self._projectile_blocked(projectile.pos, world, window_size):
            return

        if supported_by_granular_surface and dy > 0:
            projectile.pos.update(self._settled_granular_position(previous, projectile.pos, world, window_size))
            projectile.vel.y = 0.0
            projectile.vel.x *= 0.84
            projectile.spin *= 0.72
            return

        projectile.pos.update(previous)

        projectile.bounces += 1
        if dx:
            projectile.vel.x *= -0.42
            projectile.vel.y *= 0.88
        if dy:
            projectile.vel.y *= -0.36
            projectile.vel.x *= 0.74
            if abs(projectile.vel.y) < 75:
                projectile.vel.y = 0.0
        projectile.spin *= -0.62

    def _projectile_outside(self, pos: pygame.Vector2, window_size: tuple[int, int]) -> bool:
        width, height = window_size
        return (
            pos.x < GRENADE_RADIUS
            or pos.x > width - GRENADE_RADIUS
            or pos.y < GRENADE_RADIUS
            or pos.y > height - GRENADE_RADIUS
        )

    def _projectile_blocked(self, pos: pygame.Vector2, world: "World", window_size: tuple[int, int]) -> bool:
        if self._projectile_outside(pos, window_size):
            return True

        samples = (
            (0, 0),
            (GRENADE_RADIUS * 0.85, 0),
            (-GRENADE_RADIUS * 0.85, 0),
            (0, GRENADE_RADIUS * 0.85),
            (0, -GRENADE_RADIUS * 0.85),
        )
        for ox, oy in samples:
            point = (round(pos.x + ox), round(pos.y + oy))
            if world.item_contact_at_pixel(point, 1, window_size, hard_only=True, include_powders=False):
                return True
        return False

    def _projectile_granular_support(self, pos: pygame.Vector2, world: "World", window_size: tuple[int, int]) -> bool:
        samples = (
            (-GRENADE_RADIUS * 0.55, GRENADE_RADIUS * 0.92),
            (0, GRENADE_RADIUS),
            (GRENADE_RADIUS * 0.55, GRENADE_RADIUS * 0.92),
        )
        for ox, oy in samples:
            point = (round(pos.x + ox), round(pos.y + oy))
            if world.granular_support_at_pixel(point, window_size):
                return True
        return False

    def _settled_granular_position(
        self,
        previous: pygame.Vector2,
        current: pygame.Vector2,
        world: "World",
        window_size: tuple[int, int],
    ) -> pygame.Vector2:
        if self._projectile_granular_support(previous, world, window_size):
            return previous.copy()
        low = previous.copy()
        high = current.copy()
        for _ in range(7):
            middle = low.lerp(high, 0.5)
            if self._projectile_granular_support(middle, world, window_size):
                high = middle
            else:
                low = middle
        return high

    def _explode(self, projectile: GrenadeProjectile, world: "World", window_size: tuple[int, int]) -> None:
        if projectile in self.projectiles:
            self.projectiles.remove(projectile)
        point = _point(projectile.pos.x, projectile.pos.y)
        world.grenade_explosion_at_pixel(point, GRENADE_BLAST_RADIUS, window_size)
        self.effects.append(self._make_blast_effect(projectile.pos))

    def _make_blast_effect(self, pos: pygame.Vector2) -> GrenadeBlastEffect:
        fire_colors = (
            (255, 219, 110),
            (255, 145, 54),
            (226, 80, 36),
            (133, 46, 33),
        )
        spark_colors = (
            (255, 246, 174),
            (255, 211, 87),
            (255, 142, 44),
        )
        smoke_colors = (
            (114, 111, 100),
            (89, 86, 80),
            (67, 65, 61),
            (55, 54, 50),
        )
        dust_colors = (
            (156, 138, 104),
            (117, 105, 85),
            (91, 88, 80),
        )
        particles: list[BlastParticle] = []

        for _ in range(28):
            angle = self.rng.random() * math.tau
            speed = self.rng.triangular(80, 360, 180)
            direction = pygame.Vector2(math.cos(angle), math.sin(angle))
            particles.append(
                BlastParticle(
                    pos.copy(),
                    direction * speed,
                    self.rng.choice(fire_colors),
                    self.rng.uniform(2.4, 5.8),
                    self.rng.uniform(0.18, 0.42),
                    kind="fire",
                    gravity=-60.0,
                    drag=2.55,
                )
            )

        for _ in range(54):
            angle = self.rng.random() * math.tau
            speed = self.rng.triangular(250, 780, 430)
            direction = pygame.Vector2(math.cos(angle), math.sin(angle))
            particles.append(
                BlastParticle(
                    pos.copy(),
                    direction * speed,
                    self.rng.choice(spark_colors),
                    self.rng.uniform(1.0, 2.4),
                    self.rng.uniform(0.22, 0.62),
                    kind="spark",
                    gravity=500.0,
                    drag=1.35,
                )
            )

        for _ in range(76):
            angle = -math.pi / 2 + self.rng.uniform(-1.18, 1.18)
            speed = self.rng.triangular(60, 330, 150)
            direction = pygame.Vector2(math.cos(angle), math.sin(angle))
            direction.x += self.rng.uniform(-0.25, 0.25)
            particles.append(
                BlastParticle(
                    pos.copy(),
                    direction * speed,
                    self.rng.choice(smoke_colors),
                    self.rng.uniform(5.5, 13.5),
                    self.rng.uniform(0.78, 1.42),
                    kind="smoke",
                    gravity=-140.0,
                    drag=1.08,
                )
            )

        for _ in range(46):
            angle = self.rng.random() * math.tau
            speed = self.rng.triangular(90, 480, 230)
            direction = pygame.Vector2(math.cos(angle), abs(math.sin(angle)) * 0.45 + self.rng.uniform(-0.14, 0.26))
            particles.append(
                BlastParticle(
                    pos.copy(),
                    direction * speed,
                    self.rng.choice(dust_colors),
                    self.rng.uniform(2.4, 6.0),
                    self.rng.uniform(0.48, 1.08),
                    kind="dust",
                    gravity=540.0,
                    drag=2.05,
                )
            )
        return GrenadeBlastEffect(pos.copy(), particles)

    def _aim_direction(self) -> pygame.Vector2:
        direction = self.aim - self.hand
        if direction.length_squared() < 1:
            return pygame.Vector2(1, -0.1)
        return direction.normalize()

    def _throw_velocity(self) -> pygame.Vector2:
        charge = min(1.0, self.charge_time / GRENADE_MAX_CHARGE)
        speed = GRENADE_MIN_THROW_SPEED + (GRENADE_MAX_THROW_SPEED - GRENADE_MIN_THROW_SPEED) * charge
        velocity = self._aim_direction() * speed
        velocity.y -= 130 * charge
        return velocity

    def _draw_projectile(self, screen: pygame.Surface, projectile: GrenadeProjectile) -> None:
        if len(projectile.trail) > 1:
            for index, point in enumerate(projectile.trail):
                alpha = max(22, 115 - (len(projectile.trail) - index) * 9)
                pygame.draw.circle(screen, (95, 104, 87, alpha), _point(point.x, point.y), max(1, index // 4 + 1))
        self._draw_grenade(screen, projectile.pos, projectile.rotation)

    def _draw_grenade(self, screen: pygame.Surface, pos: pygame.Vector2, rotation: float) -> None:
        cx, cy = _point(pos.x, pos.y)
        direction = pygame.Vector2(math.cos(rotation), math.sin(rotation))
        normal = pygame.Vector2(-direction.y, direction.x)
        pygame.draw.circle(screen, (10, 13, 10), (cx + 2, cy + 3), GRENADE_RADIUS + 1)
        pygame.draw.circle(screen, (46, 70, 43), (cx, cy), GRENADE_RADIUS)
        pygame.draw.circle(screen, (73, 104, 62), (cx - 2, cy - 2), GRENADE_RADIUS - 3)
        pygame.draw.circle(screen, (22, 32, 24), (cx, cy), GRENADE_RADIUS, width=2)
        for offset in (-3, 2):
            a = pos - normal * (GRENADE_RADIUS - 2) + direction * offset
            b = pos + normal * (GRENADE_RADIUS - 2) + direction * offset
            pygame.draw.line(screen, (31, 47, 32), _point(a.x, a.y), _point(b.x, b.y), 1)
        for offset in (-2, 3):
            a = pos - direction * (GRENADE_RADIUS - 2) + normal * offset
            b = pos + direction * (GRENADE_RADIUS - 2) + normal * offset
            pygame.draw.line(screen, (93, 123, 76), _point(a.x, a.y), _point(b.x, b.y), 1)

        spoon = pos + normal * 8 - direction * 3
        pygame.draw.line(screen, (108, 113, 103), _point(spoon.x, spoon.y), _point((spoon + direction * 12).x, (spoon + direction * 12).y), 3)
        pin = pos - normal * 10 - direction * 2
        pygame.draw.circle(screen, (174, 180, 163), _point(pin.x, pin.y), 3, width=1)

    def _draw_throw_preview(self, screen: pygame.Surface) -> None:
        velocity = self._throw_velocity()
        start = self.hand + self._aim_direction() * (GRENADE_RADIUS + 5)
        charge = min(1.0, self.charge_time / GRENADE_MAX_CHARGE)
        for step in range(1, 13):
            t = step * 0.105
            pos = start + velocity * t + pygame.Vector2(0, GRENADE_GRAVITY * 0.5 * t * t)
            alpha = round(55 + 110 * charge * (1.0 - step / 15))
            color = (198, 218, 178, alpha)
            radius = max(2, round(4 - step * 0.16))
            dot = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(dot, color, (radius + 1, radius + 1), radius)
            screen.blit(dot, (round(pos.x) - radius - 1, round(pos.y) - radius - 1))

    def _draw_blast_effect(self, surface: pygame.Surface, effect: GrenadeBlastEffect) -> None:
        progress = min(1.0, effect.age / effect.ttl)
        flash = max(0.0, 1.0 - effect.age / 0.08)
        fireball = max(0.0, 1.0 - effect.age / 0.34)
        shock = max(0.0, 1.0 - effect.age / 0.48)
        shock_alpha = round(145 * shock)
        shock_radius = round(18 + effect.age * 360)
        center = _point(effect.pos.x, effect.pos.y)
        if shock_alpha > 0:
            self._draw_pressure_streaks(surface, effect.pos, shock_radius, shock_alpha, effect.age * 11)
        if fireball > 0:
            self._draw_flame_burst(surface, effect.pos, 34 + progress * 32, fireball, effect.age * 9)
        if flash > 0:
            self._draw_flash_star(surface, center, 21 + 12 * (1.0 - flash), round(245 * flash), effect.age * 18)

        for particle in effect.particles:
            if particle.age >= particle.ttl:
                continue
            life = 1.0 - particle.age / particle.ttl
            point = _point(particle.pos.x, particle.pos.y)
            if particle.kind == "spark":
                alpha = round(245 * life)
                tail = particle.pos - particle.vel * 0.025
                pygame.draw.line(surface, (*particle.color, alpha), point, _point(tail.x, tail.y), max(1, round(particle.radius)))
            elif particle.kind == "smoke":
                alpha = round(138 * (life ** 1.25))
                radius = max(2, round(particle.radius * (1.0 + (1.0 - life) * 1.55)))
                pygame.draw.circle(surface, (*particle.color, alpha), point, radius)
            elif particle.kind == "dust":
                alpha = round(165 * (life ** 1.15))
                radius = max(1, round(particle.radius * (0.8 + (1.0 - life) * 0.75)))
                pygame.draw.circle(surface, (*particle.color, alpha), point, radius)
            elif particle.kind == "fire":
                alpha = round(205 * life)
                stretch = particle.radius * (1.7 + (1.0 - life) * 1.8)
                width = max(2.0, particle.radius * 0.72)
                drift = pygame.Vector2(particle.vel)
                if drift.length_squared() > 0:
                    drift = drift.normalize()
                tip = particle.pos - pygame.Vector2(0, stretch * 1.8) + drift * stretch * 0.45
                left = particle.pos + pygame.Vector2(-width, stretch * 0.25)
                right = particle.pos + pygame.Vector2(width, stretch * 0.2)
                waist_left = particle.pos - pygame.Vector2(width * 0.72, stretch * 0.55)
                waist_right = particle.pos + pygame.Vector2(width * 0.72, -stretch * 0.48)
                pygame.draw.polygon(
                    surface,
                    (*particle.color, alpha),
                    (
                        _point(left.x, left.y),
                        _point(right.x, right.y),
                        _point(waist_right.x, waist_right.y),
                        _point(tip.x, tip.y),
                        _point(waist_left.x, waist_left.y),
                    ),
                )
                core_tip = particle.pos.lerp(tip, 0.68)
                pygame.draw.line(
                    surface,
                    (255, 230, 118, min(210, alpha + 28)),
                    point,
                    _point(core_tip.x, core_tip.y),
                    max(1, round(width * 0.62)),
                )
            else:
                alpha = round(218 * life)
                radius = max(2, round(particle.radius * (0.7 + (1.0 - life) * 0.7)))
                pygame.draw.circle(surface, (*particle.color, alpha), point, radius)

    def _draw_flame_burst(
        self,
        surface: pygame.Surface,
        pos: pygame.Vector2,
        radius: float,
        strength: float,
        phase: float,
    ) -> None:
        tongue_count = 9
        for index in range(tongue_count):
            spread = (index - (tongue_count - 1) / 2) / ((tongue_count - 1) / 2)
            wave = math.sin(phase + index * 1.73)
            base = pos + pygame.Vector2(spread * radius * 0.38, radius * (0.18 + 0.04 * wave))
            height = radius * (0.78 + 0.26 * math.cos(phase * 0.7 + index))
            height *= 1.0 - abs(spread) * 0.26
            width = radius * (0.11 + 0.035 * ((index * 3) % 4)) * (1.0 - abs(spread) * 0.32)
            lean = spread * radius * 0.26 + wave * radius * 0.08
            tip = base + pygame.Vector2(lean, -height)
            waist = base + pygame.Vector2(lean * 0.46, -height * 0.52)
            outer = (
                _point(base.x - width, base.y),
                _point(base.x + width, base.y),
                _point(waist.x + width * 0.72, waist.y),
                _point(tip.x, tip.y),
                _point(waist.x - width * 0.72, waist.y),
            )
            pygame.draw.polygon(surface, (208, 52, 20, round(92 * strength)), outer)

            inner_width = max(1.0, width * 0.45)
            inner_tip = base + pygame.Vector2(lean * 0.58, -height * 0.68)
            inner_waist = base + pygame.Vector2(lean * 0.28, -height * 0.38)
            inner = (
                _point(base.x - inner_width, base.y),
                _point(base.x + inner_width, base.y),
                _point(inner_waist.x + inner_width * 0.65, inner_waist.y),
                _point(inner_tip.x, inner_tip.y),
                _point(inner_waist.x - inner_width * 0.65, inner_waist.y),
            )
            pygame.draw.polygon(surface, (255, 155, 36, round(126 * strength)), inner)
            if index % 2 == 0:
                core_tip = base.lerp(inner_tip, 0.74)
                pygame.draw.line(
                    surface,
                    (255, 232, 116, round(92 * strength)),
                    _point(base.x, base.y),
                    _point(core_tip.x, core_tip.y),
                    1,
                )

    def _draw_flash_star(
        self,
        surface: pygame.Surface,
        center: tuple[int, int],
        radius: float,
        alpha: int,
        phase: float,
    ) -> None:
        pos = pygame.Vector2(center)
        points = []
        for index in range(16):
            angle = index * math.tau / 16
            length = radius * (1.0 if index % 2 == 0 else 0.34)
            length *= 0.84 + 0.16 * math.sin(phase + index * 1.7)
            points.append(_point(pos.x + math.cos(angle) * length, pos.y + math.sin(angle) * length))
        pygame.draw.polygon(surface, (255, 248, 213, alpha), points)

    def _draw_irregular_ring(
        self,
        surface: pygame.Surface,
        pos: pygame.Vector2,
        radius: float,
        color: tuple[int, int, int, int],
        width: int,
        phase: float,
    ) -> None:
        points = self._ragged_points(pos, radius, phase, count=30, upward_bias=0.0, wobble=0.08)
        pygame.draw.lines(surface, color, True, points, width)

    def _draw_pressure_streaks(
        self,
        surface: pygame.Surface,
        pos: pygame.Vector2,
        radius: float,
        alpha: int,
        phase: float,
    ) -> None:
        for index in range(14):
            angle = index * math.tau / 14 + math.sin(phase + index) * 0.08
            start_radius = radius * (0.58 + 0.04 * math.sin(index * 2.1 + phase))
            end_radius = radius * (0.9 + 0.08 * math.cos(index * 1.7 - phase))
            direction = pygame.Vector2(math.cos(angle), math.sin(angle))
            start = pos + direction * start_radius
            end = pos + direction * end_radius
            pygame.draw.line(surface, (255, 239, 196, max(0, alpha - 35)), _point(start.x, start.y), _point(end.x, end.y), 1)

    def _ragged_points(
        self,
        pos: pygame.Vector2,
        radius: float,
        phase: float,
        *,
        count: int,
        upward_bias: float,
        wobble: float = 0.24,
    ) -> list[tuple[int, int]]:
        points: list[tuple[int, int]] = []
        for index in range(count):
            angle = index * math.tau / count
            upward = max(0.0, -math.sin(angle))
            noise = math.sin(index * 2.31 + phase) * 0.55 + math.sin(index * 4.17 - phase * 0.7) * 0.45
            length = radius * (1.0 + noise * wobble + upward * upward_bias)
            points.append(_point(pos.x + math.cos(angle) * length, pos.y + math.sin(angle) * length))
        return points
