"""Fixed application catalog for the first Windows companion release."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypedDict

from jarvis_companion.schemas import AppId


@dataclass(frozen=True, slots=True)
class AppDefinition:
    """An application target compiled into the companion, not supplied by the model."""

    id: AppId
    name: str
    command: tuple[str, ...] | None = None
    browser_url: str | None = None
    window_match_terms: tuple[str, ...] = ()


class SupportedAppStatus(TypedDict):
    id: str
    name: str
    running: bool


APP_CATALOG: dict[AppId, AppDefinition] = {
    "notepad": AppDefinition(
        id="notepad",
        name="Notepad",
        command=("notepad.exe",),
        window_match_terms=("notepad",),
    ),
    "calculator": AppDefinition(
        id="calculator",
        name="Calculator",
        command=("calc.exe",),
        window_match_terms=("calculator",),
    ),
    "browser": AppDefinition(
        id="browser",
        name="Default browser",
        browser_url="about:blank",
        window_match_terms=("chrome", "edge", "firefox", "brave", "opera", "browser"),
    ),
}


def get_app_definition(app_id: str) -> AppDefinition:
    """Resolve a supported ID to its fixed definition or reject it."""

    if not isinstance(app_id, str) or app_id not in APP_CATALOG:
        raise ValueError("Unsupported application ID.")
    return APP_CATALOG[app_id]  # type: ignore[index]


def list_supported_apps(
    window_titles: list[str] | tuple[str, ...] | set[str],
) -> list[SupportedAppStatus]:
    """Return the app catalog with read-only, title-based running status."""

    normalized_titles = tuple(
        title.casefold()
        for title in window_titles
        if isinstance(title, str) and title.strip()
    )
    result: list[SupportedAppStatus] = []

    for definition in APP_CATALOG.values():
        running = any(
            term in title
            for term in definition.window_match_terms
            for title in normalized_titles
        )
        result.append({
            "id": definition.id,
            "name": definition.name,
            "running": running,
        })

    return result
