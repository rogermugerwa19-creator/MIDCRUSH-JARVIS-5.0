"""The pointer may hover over JARVIS, but input must never target it."""

from core import screenact


def test_hover_can_move_pointer_over_assistant_window(monkeypatch):
    point = screenact.Point(120, 140, origin="user", label="compact JARVIS window")
    monkeypatch.setattr(screenact, "_on_screen", lambda _x, _y: True)
    monkeypatch.setattr(screenact, "_lands_on_self", lambda _x, _y: True)

    resolved, refusal = screenact._resolve(point, "hover")

    assert refusal is None
    assert resolved == point


def test_click_remains_blocked_over_assistant_window(monkeypatch):
    point = screenact.Point(120, 140, origin="user", label="compact JARVIS window")
    monkeypatch.setattr(screenact, "_on_screen", lambda _x, _y: True)
    monkeypatch.setattr(screenact, "_lands_on_self", lambda _x, _y: True)

    resolved, refusal = screenact._resolve(point, "click")

    assert resolved is None
    assert refusal is not None
    assert "own window" in refusal.error
