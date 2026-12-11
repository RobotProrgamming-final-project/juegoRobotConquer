"""Tests of the game engine and of the input validation, without ROS and without a window.

Run from the package folder:  python3 -m pytest test/test_engine.py
"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PACKAGE_DIR, "src"))

import pytest  # noqa: E402

from robot_info import engine  # noqa: E402
from robot_info.engine import CommandKeys, CyberDroneGame  # noqa: E402


@pytest.fixture
def game():
    os.chdir(os.path.join(PACKAGE_DIR, "assets"))
    game = CyberDroneGame(window_size=(640, 360))
    yield game
    game.close()


def play(game, commands, frames):
    for _ in range(frames):
        game.frame(CommandKeys(commands))


def test_command_keys_translate_commands_to_pygame_keys():
    import pygame
    keys = CommandKeys({"LEFT", "SHOOT"})
    assert keys[pygame.K_LEFT] and keys[pygame.K_SPACE]
    assert not keys[pygame.K_RIGHT]
    assert not keys[pygame.K_a]  # keys without a command are never pressed


def test_start_is_ignored_until_the_player_data_arrives(game):
    game.can_start = False
    game.command("START")
    assert game.state == "WELCOME"
    game.can_start = True
    game.command("START")
    assert game.state == "PLAYING"


def test_arrow_commands_move_the_drone(game):
    game.command("START")
    x, y = game.player.x, game.player.y
    play(game, {"RIGHT"}, 30)
    assert game.player.x > x + 50
    play(game, {"UP"}, 30)
    assert game.player.y < y - 50
    play(game, {"LEFT"}, 60)
    assert game.player.x < x + 50


def test_drone_stops_when_no_command_is_active(game):
    game.command("START")
    play(game, {"RIGHT"}, 30)
    play(game, set(), 60)
    x = game.player.x
    play(game, set(), 30)
    assert abs(game.player.x - x) < 1


def test_shoot_creates_player_projectiles(game):
    game.command("START")
    play(game, {"SHOOT"}, 5)
    assert any(p.is_player for p in game.projectiles)


def test_difficulty_by_name(game):
    assert game.set_difficulty("hard") and game.current_difficulty == "HARD"
    assert not game.set_difficulty("nightmare") and game.current_difficulty == "HARD"


def test_player_color_values(game):
    assert game.set_player_color(1) and game.set_player_color(3)
    assert not game.set_player_color(0) and not game.set_player_color(4)
    game.command("START")
    assert game.player.color == engine.PLAYER_COLORS[3]
    game.set_player_color(2)
    assert game.player.color is None  # purple is the original sprite
    play(game, set(), 2)  # drawing with and without tint must not fail


def test_pause_menu(game):
    game.command("START")
    game.command("PAUSE")
    assert game.state == "PAUSED"
    y = game.player.y
    play(game, {"DOWN"}, 20)
    assert game.player.y == y  # nothing moves while paused
    game.command("PAUSE")
    assert game.state == "PLAYING"
    game.command("PAUSE")
    game.command("DOWN")
    game.command("DOWN")
    game.command("START")  # third option: MAIN MENU
    assert game.state == "WELCOME"


def test_death_leads_to_game_over_and_enter_goes_back_to_welcome(game):
    game.command("START")
    game.player.hp = 1
    game.player.take_damage(50, game.audio, game.particles)
    for _ in range(600):
        game.frame(CommandKeys())
        if game.state == "GAME_OVER":
            break
    assert game.state == "GAME_OVER"
    game.result_published = True
    play(game, set(), 2)
    game.command("START")
    assert game.state == "WELCOME"


def test_killing_an_enemy_gives_points(game):
    game.set_difficulty("EASY")
    game.command("START")
    for _ in range(60 * 60):
        commands = {"SHOOT"}
        ahead = [e for e in game.enemies if e.x > game.player.x]
        if ahead:
            target = min(ahead, key=lambda e: e.x)
            if target.y < game.player.y - 12:
                commands.add("UP")
            elif target.y > game.player.y + 12:
                commands.add("DOWN")
        game.frame(CommandKeys(commands))
        if game.enemies_killed:
            break
    assert game.enemies_killed >= 1 and game.score > 0


def test_screenshot_is_saved(game, tmp_path):
    game.screenshot_dir = str(tmp_path)
    path = game.save_screenshot()
    assert os.path.getsize(path) > 1000


# --- validation of info_user_node (the functions do not need a ROS master) ---
def load_info_user_node():
    pytest.importorskip("rospy")
    pytest.importorskip("robotinfo_msgs")
    spec = importlib.util.spec_from_file_location(
        "info_user_node", os.path.join(PACKAGE_DIR, "scripts", "info_user_node.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.InfoUserNode


def test_user_data_validation():
    node = load_info_user_node()
    assert node._valid_name("  Lucas   Kowalski ") == "Lucas Kowalski"
    assert node._valid_username("luk4sk4") == "luk4sk4"
    assert node._valid_age(" 21 ") == 21
    assert node._valid_difficulty("HARD") == "hard" and node._valid_difficulty("") == ""
    for function, bad in ((node._valid_name, "X1"), (node._valid_name, "A"),
                          (node._valid_username, "ab"), (node._valid_username, "with space"),
                          (node._valid_age, "abc"), (node._valid_age, "0"), (node._valid_age, "200"),
                          (node._valid_difficulty, "ultra")):
        with pytest.raises(ValueError):
            function(bad)
