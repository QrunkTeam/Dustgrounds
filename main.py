from __future__ import annotations

import pygame

from dustgrounds.config import FPS, WINDOW_SIZE
from dustgrounds.elements import Element
from dustgrounds.player import Player
from dustgrounds.renderer import Renderer
from dustgrounds.ui import TOOL_SPAWN, TOOL_VACUUM, UI
from dustgrounds.weapons import GrenadeController, SledgeHammerController
from dustgrounds.world import World


def run() -> None:
    pygame.init()
    pygame.display.set_caption("Dustgrounds")
    screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
    clock = pygame.time.Clock()

    world = World.from_window_size(*WINDOW_SIZE)
    world.reset_to_default_map()
    renderer = Renderer(world.width, world.height)
    ui = UI()
    hammer = SledgeHammerController()
    grenade = GrenadeController()
    player = Player.spawn(world)
    ui.set_viewport(screen.get_size())

    selected = Element.SAND
    brush_radius = 7
    paused = False
    rain_enabled = False
    time_scale = 1.0
    tool_mode = TOOL_SPAWN
    step_credit = 0.0
    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        ui.set_viewport(screen.get_size())
        mouse_pos = pygame.mouse.get_pos()
        grenade_throw_requested = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.VIDEORESIZE:
                width = max(900, event.w)
                height = max(560, event.h)
                screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
                ui.set_viewport(screen.get_size())

            elif event.type == pygame.TEXTINPUT:
                ui.handle_text_input(event.text)

            elif event.type == pygame.KEYDOWN:
                if ui.handle_keydown(event):
                    continue
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_t, pygame.K_PAUSE):
                    paused = not paused
                elif event.key == pygame.K_c:
                    world.reset_to_default_map()
                elif event.key == pygame.K_r:
                    rain_enabled = not rain_enabled
                elif event.key == pygame.K_p:
                    player = Player.spawn(world)
                elif event.key == pygame.K_1:
                    selected = Element.SAND
                elif event.key == pygame.K_2:
                    selected = Element.WATER
                elif event.key == pygame.K_3:
                    selected = Element.LAVA
                elif event.key == pygame.K_4:
                    selected = Element.DIRT
                elif event.key == pygame.K_5:
                    selected = Element.SLEDGE_HAMMER
                    tool_mode = TOOL_SPAWN
                elif event.key == pygame.K_6:
                    selected = Element.GRENADE
                    tool_mode = TOOL_SPAWN
                elif event.key == pygame.K_7:
                    selected = Element.FIRE_EXTINGUISHER
                    tool_mode = TOOL_SPAWN
                elif event.key == pygame.K_s:
                    tool_mode = TOOL_SPAWN
                elif event.key == pygame.K_v:
                    tool_mode = TOOL_VACUUM
                elif event.key == pygame.K_LEFTBRACKET:
                    brush_radius = max(1, brush_radius - 1)
                elif event.key == pygame.K_RIGHTBRACKET:
                    brush_radius = min(30, brush_radius + 1)
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    time_scale = max(0.25, time_scale - 0.25)
                elif event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                    time_scale = min(4.0, time_scale + 0.25)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 4:
                    if ui.contains(event.pos):
                        ui.handle_wheel(event.button)
                    else:
                        brush_radius = min(30, brush_radius + 1)
                elif event.button == 5:
                    if ui.contains(event.pos):
                        ui.handle_wheel(event.button)
                    else:
                        brush_radius = max(1, brush_radius - 1)
                else:
                    action = ui.handle_click(
                        event.pos,
                        world=world,
                        selected=selected,
                        brush_radius=brush_radius,
                        paused=paused,
                        rain_enabled=rain_enabled,
                        time_scale=time_scale,
                        tool_mode=tool_mode,
                    )
                    selected = action.selected
                    brush_radius = action.brush_radius
                    paused = action.paused
                    rain_enabled = action.rain_enabled
                    time_scale = action.time_scale
                    tool_mode = action.tool_mode
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 3:
                    grenade_throw_requested = True
        keys = pygame.key.get_pressed()
        buttons = pygame.mouse.get_pressed(3)
        controls_enabled = not getattr(ui, "search_active", False)
        hammer_equipped = tool_mode == TOOL_SPAWN and selected == Element.SLEDGE_HAMMER
        grenade_equipped = tool_mode == TOOL_SPAWN and selected == Element.GRENADE
        extinguisher_equipped = tool_mode == TOOL_SPAWN and selected == Element.FIRE_EXTINGUISHER
        weapon_equipped = hammer_equipped or grenade_equipped
        brush_item_equipped = weapon_equipped or extinguisher_equipped
        player.update(
            world,
            keys if controls_enabled else None,
            mouse_pos,
            screen.get_size(),
            dt,
            affect_world=not paused,
        )
        if (
            controls_enabled
            and not paused
            and (keys[pygame.K_f] or (extinguisher_equipped and buttons[0]))
            and not weapon_equipped
            and not ui.contains(mouse_pos)
        ):
            player.interact(world, selected, tool_mode, brush_radius, screen.get_size(), mouse_pos)
        else:
            player.release_interaction()

        if hammer_equipped:
            hammer_holding = controls_enabled and not paused and not ui.contains(mouse_pos) and (buttons[0] or keys[pygame.K_f])
            hammer.update_held(
                player.hand_position(world, screen.get_size(), mouse_pos),
                mouse_pos,
                dt,
                world,
                screen.get_size(),
                holding=hammer_holding,
            )
        else:
            hammer.hide()

        grenade_hand = player.hand_position(world, screen.get_size(), mouse_pos)
        grenade_can_use = controls_enabled and not paused and not ui.contains(mouse_pos)
        if grenade_equipped:
            if grenade_throw_requested and grenade.charging:
                if grenade_can_use:
                    grenade.release_throw(grenade_hand, mouse_pos)
                else:
                    grenade.cancel_charge()
            else:
                grenade.update_held(
                    grenade_hand,
                    mouse_pos,
                    dt,
                    charging=grenade_can_use and buttons[0] and buttons[2],
                    visible=True,
                )
        else:
            grenade.cancel_charge()
            grenade.held_visible = False

        if not paused:
            grenade.update_projectiles(dt, world, screen.get_size())

        if not paused and not ui.contains(mouse_pos):
            if tool_mode == TOOL_SPAWN and buttons[0] and not brush_item_equipped:
                world.paint_at_pixel(mouse_pos, selected, brush_radius, screen.get_size())
            elif tool_mode == TOOL_VACUUM and buttons[0]:
                world.vacuum_at_pixel(mouse_pos, brush_radius * 3, screen.get_size())
            elif buttons[2]:
                world.erase_at_pixel(mouse_pos, brush_radius, screen.get_size())

        if not paused:
            step_credit += time_scale
            while step_credit >= 1.0:
                if rain_enabled:
                    world.add_rain()
                world.step()
                step_credit -= 1.0

        renderer.draw(screen, world)
        player.draw(screen, world, mouse_pos, selected=selected, draw_tool=not weapon_equipped)
        if hammer_equipped:
            hammer.draw(screen)
        grenade.draw(screen)
        ui.draw(
            screen,
            selected=selected,
            brush_radius=brush_radius,
            paused=paused,
            rain_enabled=rain_enabled,
            time_scale=time_scale,
            fps=clock.get_fps(),
            tool_mode=tool_mode,
        )
        if not ui.contains(mouse_pos) and not brush_item_equipped:
            renderer.draw_brush(screen, mouse_pos, brush_radius, selected, tool_mode)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    run()
