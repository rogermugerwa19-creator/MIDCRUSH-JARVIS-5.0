"""Real execution bridge invoking preserved MIDCRUSH-JARVIS OS actions and agents."""
from __future__ import annotations

import platform
from typing import Any

from bridge.event_bus import bus

_WINDOW_ACTION_MAP = {
    "list_windows": "list",
    "list": "list",
    "minimize_window": "minimize",
    "minimize": "minimize",
    "maximize_window": "maximize",
    "maximize": "maximize",
    "restore_window": "restore",
    "restore": "restore",
    "focus_window": "focus",
    "focus": "focus",
    "snap_left": "snap_left",
    "snap_right": "snap_right",
    "move_to_monitor": "move_to_monitor",
    "volume": "volume",
    "close_others": "close_others",
}

_COMPUTER_ACTIONS = {
    "screenshot",
    "screen_read",
    "diagnose",
    "screen_find",
    "wait_for",
}


class _BridgePlayer:
    """Thread-safe minimal player shim bridging legacy tool callbacks into the 5.0 EventBus."""

    def write_log(self, text: str) -> None:
        bus.publish("engine.log", {"message": str(text)})

    def show_content(self, title: str, text: str) -> None:
        bus.publish("engine.content", {"title": str(title), "text": str(text)})


_PLAYER = _BridgePlayer()


def execute_os_action(
    action: str,
    target: str = "",
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Dispatch an approved desktop action into the preserved MIDCRUSH-JARVIS action modules.

    Returns a structured dict with honest `ok`, `action`, `result`, and `platform`.
    Never raises and never fakes success when an OS dependency is missing.
    """
    act = str(action or "").strip().lower()
    extra = dict(params or {})

    try:
        if act in _WINDOW_ACTION_MAP:
            from actions.window_control import window_control  # type: ignore

            call_params: dict[str, Any] = {"action": _WINDOW_ACTION_MAP[act], **extra}
            if target:
                call_params.setdefault("app", target)
            result = window_control(call_params, player=_PLAYER)
            text = str(result or "")
            failed = any(
                tok in text.lower()
                for tok in ("could not", "unavailable", "not installed", "no window", "failed", "not supported", "error")
            )
            return {
                "ok": not failed,
                "action": act,
                "target": target,
                "result": text or "No output returned by window_control.",
                "platform": platform.system(),
            }

        if act in _COMPUTER_ACTIONS:
            from actions.computer_control import computer_control  # type: ignore

            call_params = {"action": act, **extra}
            if target:
                call_params.setdefault("app", target)
            result = computer_control(call_params, response=None, player=_PLAYER, session_memory=None)
            text = str(result or "")
            failed = any(
                tok in text.lower()
                for tok in ("could not", "unavailable", "not installed", "failed", "error", "permission")
            )
            return {
                "ok": not failed,
                "action": act,
                "target": target,
                "result": text or "No output returned by computer_control.",
                "platform": platform.system(),
            }

        return {
            "ok": False,
            "action": act,
            "target": target,
            "result": f"Unsupported desktop action '{act}'.",
            "platform": platform.system(),
        }
    except Exception as exc:
        return {
            "ok": False,
            "action": act,
            "target": target,
            "result": f"Execution unavailable on {platform.system()}: {exc}",
            "platform": platform.system(),
        }
