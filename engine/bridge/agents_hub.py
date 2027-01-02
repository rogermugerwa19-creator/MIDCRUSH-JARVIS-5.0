"""Specialized multi-agent registry matching the 5-agent Overview hub."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from bridge.event_bus import bus

AGENTS_DIR = Path(__file__).resolve().parent.parent / "agents"

_DISPLAY_ORDER = ["image", "copywriter", "researcher", "publisher", "general"]
_DISPLAY_META: dict[str, dict[str, str]] = {
    "image": {"title": "Image agent", "role": "Visuals, prompts & media assets", "icon": "image"},
    "copywriter": {"title": "Copywriter", "role": "Emails, captions & executive briefs", "icon": "pen"},
    "researcher": {"title": "Research agent", "role": "Deep web search & verified reports", "icon": "search"},
    "publisher": {"title": "Publisher", "role": "Cross-app publishing with approvals", "icon": "send"},
    "general": {"title": "Assistant agent", "role": "Voice, Windows OS & task coordination", "icon": "sparkles"},
}


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, parts[2].strip()


class AgentsHub:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._states: dict[str, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        with self._lock:
            discovered: dict[str, dict[str, Any]] = {}
            if AGENTS_DIR.exists():
                for path in sorted(AGENTS_DIR.glob("*.md")):
                    raw = path.read_text(encoding="utf-8", errors="ignore")
                    meta, body = _parse_frontmatter(raw)
                    aid = meta.get("name") or path.stem
                    display = _DISPLAY_META.get(aid, {})
                    discovered[aid] = {
                        "id": aid,
                        "title": display.get("title") or meta.get("title") or aid.title(),
                        "description": meta.get("description") or display.get("role") or "",
                        "role": display.get("role") or meta.get("description") or "",
                        "icon": display.get("icon") or "bot",
                        "tools": [t.strip() for t in meta.get("tools", "").split(",") if t.strip()],
                        "status": self._states.get(aid, {}).get("status", "ready"),
                        "current_task": self._states.get(aid, {}).get("current_task", ""),
                        "system_prompt_preview": body[:240],
                    }
            # Ensure core 5 always exist even if files are moved
            for aid in _DISPLAY_ORDER:
                if aid not in discovered:
                    display = _DISPLAY_META[aid]
                    discovered[aid] = {
                        "id": aid,
                        "title": display["title"],
                        "description": display["role"],
                        "role": display["role"],
                        "icon": display["icon"],
                        "tools": [],
                        "status": "ready",
                        "current_task": "",
                        "system_prompt_preview": "",
                    }
            self._states = discovered

    def list_agents(self) -> list[dict[str, Any]]:
        with self._lock:
            ordered = [self._states[k] for k in _DISPLAY_ORDER if k in self._states]
            extras = [v for k, v in self._states.items() if k not in _DISPLAY_ORDER]
            return ordered + extras

    def set_status(self, agent_id: str, status: str, current_task: str = "") -> dict[str, Any] | None:
        with self._lock:
            if agent_id not in self._states:
                return None
            self._states[agent_id]["status"] = status
            self._states[agent_id]["current_task"] = current_task
            snapshot = dict(self._states[agent_id])
        bus.publish("agent.state", snapshot)
        return snapshot
