"""Thread-safe async event bus fanning out live JARVIS telemetry to WebSockets."""
from __future__ import annotations

import asyncio
import threading
import time
from collections import deque
from typing import Any, Callable


class EventBus:
    """Broadcasts structured JSON events to connected UI WebSocket clients."""

    def __init__(self, history_size: int = 200) -> None:
        self._lock = threading.RLock()
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._history: deque[dict[str, Any]] = deque(maxlen=history_size)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        with self._lock:
            self._loop = loop

    def subscribe(self, maxsize: int = 100) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=maxsize)
        with self._lock:
            self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        with self._lock:
            self._subscribers.discard(queue)

    def history(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._history)
        return items[-limit:]

    def publish(self, event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        event = {
            "type": event_type,
            "payload": payload or {},
            "timestamp": time.time(),
        }
        with self._lock:
            self._history.append(event)
            subs = list(self._subscribers)
            loop = self._loop

        if not subs:
            return event

        def _deliver() -> None:
            for q in subs:
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    try:
                        q.get_nowait()
                        q.put_nowait(event)
                    except Exception:
                        pass

        if loop is not None and loop.is_running():
            try:
                running = asyncio.get_running_loop()
                if running is loop:
                    _deliver()
                else:
                    loop.call_soon_threadsafe(_deliver)
            except RuntimeError:
                loop.call_soon_threadsafe(_deliver)
        else:
            _deliver()

        return event


bus = EventBus()
