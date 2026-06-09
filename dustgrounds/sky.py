from __future__ import annotations

import math
import random
from typing import Tuple

import pygame


class Sky:
    def __init__(self, seed: int = 0) -> None:
        self.seed = seed
        self.cache: dict[Tuple[int, int], dict] = {}
        # Number of ticks for a full day cycle; tuned for pleasant visuals
        self.DAY_LENGTH = 4800
        self.cloud_layers = 2

    def _blend_color(self, a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
        return (
            int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t),
        )

    def _ensure_cache(self, size: tuple[int, int]) -> dict:
        if size in self.cache:
            return self.cache[size]

        width, height = size
        rng = random.Random((self.seed ^ (width << 16) ^ height) & 0xFFFFFFFF)

        # Use fractal Brownian motion (FBM) / value noise to generate cloud layers
        layers: list[pygame.Surface] = []
        area = max(1, width * height)

        def _fbm_noise(small_w: int, small_h: int, seed_offset: int, octaves: int = 4, persistence: float = 0.5) -> list[list[float]]:
            grid_data = [[0.0 for _ in range(small_w)] for _ in range(small_h)]
            amplitude = 1.0
            total_amp = 0.0
            for octave in range(octaves):
                freq = 2 ** octave
                cg_w = max(2, small_w // freq + 1)
                cg_h = max(2, small_h // freq + 1)
                rng = random.Random(self.seed + seed_offset + octave * 1031)
                # coarse grid
                grid = [[rng.random() for _ in range(cg_w)] for _ in range(cg_h)]

                for y in range(small_h):
                    gy = (y / max(1, small_h - 1)) * (cg_h - 1)
                    iy = int(math.floor(gy))
                    fy = gy - iy
                    sy = fy * fy * (3 - 2 * fy)
                    iy1 = min(iy + 1, cg_h - 1)
                    for x in range(small_w):
                        gx = (x / max(1, small_w - 1)) * (cg_w - 1)
                        ix = int(math.floor(gx))
                        fx = gx - ix
                        sx = fx * fx * (3 - 2 * fx)
                        ix1 = min(ix + 1, cg_w - 1)
                        a = grid[iy][ix]
                        b = grid[iy][ix1]
                        c = grid[iy1][ix]
                        d = grid[iy1][ix1]
                        lerp1 = a + (b - a) * sx
                        lerp2 = c + (d - c) * sx
                        val = lerp1 + (lerp2 - lerp1) * sy
                        grid_data[y][x] += val * amplitude

                total_amp += amplitude
                amplitude *= persistence

            # normalize
            if total_amp > 0:
                for y in range(small_h):
                    row = grid_data[y]
                    for x in range(small_w):
                        row[x] /= total_amp
            return grid_data

        for layer_idx in range(self.cloud_layers):
            # small surface to generate noise then scale up for smoothness
            small_w = max(96, width // 8)
            small_h = max(48, height // 8)
            octaves = 5 if layer_idx == 0 else 3
            persistence = 0.52 if layer_idx == 0 else 0.5
            noise = _fbm_noise(small_w, small_h, layer_idx * 791, octaves=octaves, persistence=persistence)

            surf_small = pygame.Surface((small_w, small_h), pygame.SRCALPHA)
            threshold = 0.50 - layer_idx * 0.08
            softness = 0.14
            for y in range(small_h):
                for x in range(small_w):
                    v = noise[y][x]
                    # shape clouds: increase contrast and apply smoothstep
                    t = (v - threshold) / max(1e-6, softness)
                    if t <= 0:
                        continue
                    # clamp to [0,1] to avoid negative smoothstep results
                    t = max(0.0, min(1.0, t))
                    # smoothstep
                    s = t * t * (3 - 2 * t)
                    s = max(0.0, min(1.0, s))
                    alpha = int((s ** 1.25) * 255)
                    if alpha > 0:
                        surf_small.set_at((x, y), (255, 255, 255, alpha))

            surf = pygame.transform.smoothscale(surf_small, size)
            layers.append(surf)

        stars = pygame.Surface(size, pygame.SRCALPHA)
        star_count = max(80, area // 15000)
        for _ in range(star_count):
            x = rng.randint(0, max(0, width - 1))
            y = rng.randint(0, max(0, int(height * 0.45)))
            a = rng.randint(110, 255)
            r = rng.choice((1, 1, 1, 2))
            pygame.draw.circle(stars, (255, 255, 255, a), (x, y), r)

        data = {"clouds": layers, "stars": stars}
        self.cache[size] = data
        if len(self.cache) > 6:
            oldest = next(iter(self.cache))
            if oldest != size:
                self.cache.pop(oldest, None)
        return data

    def render(self, screen: pygame.Surface, world, size: tuple[int, int]) -> None:
        width, height = size
        if width <= 0 or height <= 0:
            return

        ticks = getattr(world, "tick", 0)
        t = (ticks % self.DAY_LENGTH) / self.DAY_LENGTH
        # sun_strength goes 0 -> 1 -> 0 over the day; 1 is noon
        sun_strength = max(0.0, math.sin(t * math.pi))

        # Base palettes
        night_top = (6, 8, 20)
        night_bottom = (2, 4, 12)
        day_top = (66, 150, 255)
        day_bottom = (155, 205, 255)
        dawn_top = (120, 70, 140)
        dawn_bottom = (255, 140, 80)

        # Warm dawn/dusk influence when sun is near horizon
        dawn_influence = max(0.0, 1.0 - abs(sun_strength - 0.0) / 0.18)

        top = self._blend_color(night_top, day_top, sun_strength)
        bottom = self._blend_color(night_bottom, day_bottom, sun_strength)

        if dawn_influence > 0.0:
            bottom = self._blend_color(bottom, dawn_bottom, min(1.0, dawn_influence))
            top = self._blend_color(top, dawn_top, min(1.0, dawn_influence * 0.6))

        # Vertical gradient
        for y in range(height):
            ty = y / max(1, height - 1)
            color = self._blend_color(top, bottom, ty)
            pygame.draw.line(screen, color, (0, y), (width, y))

        # Sun position
        sun_angle = t * math.pi
        sun_x = int(width * (0.5 + math.cos(sun_angle) * 0.45))
        sun_y = int(height * (0.12 + math.sin(sun_angle) * 0.35))
        sun_radius = max(10, int(width * 0.07 * (0.6 + sun_strength * 0.8)))
        sun_color = (255, 250, 214)
        for i in range(6, 0, -1):
            r = int(sun_radius * (i / 6.0))
            a = int(60 * (i / 6.0) * (0.35 + sun_strength * 0.65))
            pygame.draw.circle(screen, (*sun_color, a), (sun_x, sun_y), r)

        cache = self._ensure_cache(size)

        # Stars - visible when sun_strength is low
        star_alpha = int(255 * max(0.0, 0.65 - sun_strength))
        if star_alpha > 6:
            star_surf = cache["stars"].copy()
            star_surf.fill((255, 255, 255, star_alpha), special_flags=pygame.BLEND_RGBA_MULT)
            screen.blit(star_surf, (0, 0))

        # Cloud layers with parallax
        for idx, layer in enumerate(cache["clouds"]):
            # speed scaled by screen width for consistent motion between window sizes
            speed = (0.2 + idx * 0.18) * (width / 600.0)
            offset = int((ticks * speed) % width)
            base_alpha = 180 if idx == 0 else 110
            layer_alpha = int(base_alpha * (0.45 + 0.55 * sun_strength))
            surf = layer.copy()
            surf.fill((255, 255, 255, layer_alpha), special_flags=pygame.BLEND_RGBA_MULT)
            screen.blit(surf, (-offset, 0))
            screen.blit(surf, (-offset + width, 0))
