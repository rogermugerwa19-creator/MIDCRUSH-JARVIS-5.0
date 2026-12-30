"""Narrow Windows desktop adapter for the fixed application catalog."""

from __future__ import annotations

import platform as host_platform
import subprocess
import webbrowser
from dataclasses import dataclass
from typing import Callable, Iterable, Literal

from jarvis_companion.app_catalog import get_app_definition, list_supported_apps

OpenStatus = Literal["started", "already_running"]


@dataclass(frozen=True, slots=True)
class OpenAppResult:
    app_id: str
    status: OpenStatus


def get_running_window_titles(*, platform_name: str | None = None) -> set[str]:
    """Read visible top-level UIA window titles; never activate or interact with them."""

    current_platform = platform_name or host_platform.system().lower()
    if current_platform not in {"win32", "windows"}:
        return set()

    try:
        from pywinauto import Desktop
    except ImportError as exc:  # pragma: no cover - Windows optional dependency
        raise RuntimeError(
            "Windows window discovery requires the 'windows' companion extra."
        ) from exc

    try:  # pragma: no cover - requires a real Windows desktop session
        windows = Desktop(backend="uia").windows()
        return {
            title.strip()
            for window in windows
            if (title := window.window_text()).strip()
        }
    except Exception as exc:  # pragma: no cover - provider/desktop-specific failure
        raise RuntimeError("Could not read Windows application windows.") from exc


def open_allowlisted_app(
    app_id: str,
    *,
    window_titles: Iterable[str] | None = None,
    popen: Callable[..., object] | None = None,
    browser_open: Callable[[str], bool] | None = None,
    platform_name: str | None = None,
) -> OpenAppResult:
    """Open one catalogued app using a fixed target and never invoking a shell."""

    # Resolve the ID before checking the platform or invoking any launcher.
    definition = get_app_definition(app_id)
    current_platform = platform_name or host_platform.system().lower()
    titles = list(window_titles) if window_titles is not None else list(
        get_running_window_titles(platform_name=current_platform)
    )
    status = {app["id"]: app["running"] for app in list_supported_apps(titles)}

    if status[definition.id]:
        return OpenAppResult(app_id=definition.id, status="already_running")

    if definition.browser_url is not None:
        open_url = browser_open or webbrowser.open_new_tab
        if not open_url(definition.browser_url):
            raise RuntimeError("The default browser could not be opened.")
        return OpenAppResult(app_id=definition.id, status="started")

    if current_platform not in {"win32", "windows"}:
        raise RuntimeError("Windows applications can only be opened by the Windows companion.")

    if not definition.command:
        raise RuntimeError("The application has no registered launch target.")

    launch = popen or subprocess.Popen
    launch(list(definition.command), shell=False, close_fds=True)
    return OpenAppResult(app_id=definition.id, status="started")
