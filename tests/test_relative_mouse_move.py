"""Regression tests for natural relative mouse movement."""
from __future__ import annotations

from types import SimpleNamespace

import actions.computer_control as computer_control
from core import screenact, screenview


class _FakeMouse:
    def __init__(self, position=(500, 400), size=(1200, 900)):
        self._position = position
        self._size = size

    def position(self):
        return self._position

    def size(self):
        return self._size


def test_relative_up_and_down_uses_current_pointer_and_returns_to_origin(monkeypatch):
    mouse = _FakeMouse()
    moves = []
    monkeypatch.setattr(computer_control, "_require_pyautogui", lambda: None)
    monkeypatch.setattr(computer_control, "pyautogui", mouse)
    monkeypatch.setattr(
        screenview, "virtual_rect",
        lambda: {"left": 0, "top": 0, "width": 1200, "height": 900},
    )

    def move(point, duration=0.42):
        moves.append((point.x, point.y, duration))
        return SimpleNamespace(ok=True, error="")

    monkeypatch.setattr(screenact, "move_pointer", move)

    result = computer_control._move_relative("up and down", 80)

    assert [(x, y) for x, y, _ in moves] == [
        (500, 320), (500, 480), (500, 400)
    ]
    assert "status=done" in result


def test_relative_movement_clamps_to_virtual_desktop(monkeypatch):
    mouse = _FakeMouse(position=(500, -190))
    moves = []
    monkeypatch.setattr(computer_control, "_require_pyautogui", lambda: None)
    monkeypatch.setattr(computer_control, "pyautogui", mouse)
    monkeypatch.setattr(
        screenview, "virtual_rect",
        lambda: {"left": -800, "top": -200, "width": 2000, "height": 1200},
    )
    monkeypatch.setattr(
        screenact, "move_pointer",
        lambda point, duration=0.42: (
            moves.append((point.x, point.y)) or SimpleNamespace(ok=True, error="")
        ),
    )

    result = computer_control._move_relative("up", 100)

    assert moves == [(500, -200)]
    assert "status=done" in result
