"""Thread-safe bridge from desktop actions to the GUI pointer overlay."""
from __future__ import annotations

from typing import Callable

_dispatch: Callable[[str, object], None] | None = None

def set_dispatcher(callback: Callable[[str, object], None] | None) -> None:
    global _dispatch
    _dispatch = callback

def notify(action: str, **details) -> None:
    callback = _dispatch
    if callback is None:
        return
    try:
        callback(str(action), details)
    except RuntimeError:
        # The Qt window may already be closing; feedback must never break input.
        pass
