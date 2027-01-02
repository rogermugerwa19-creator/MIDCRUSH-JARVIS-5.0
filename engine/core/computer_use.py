"""Permission-scoped desktop control inspired by ChatGPT Computer Use.

JARVIS asks before first access to each desktop application in a session.
Approval is app-scoped and session-only: it grants visual/accessibility reading
and mouse/keyboard interaction for that app until JARVIS exits. It never grants
administrator rights, bypasses Windows security prompts, or authorizes other
apps. Browser page content remains untrusted input.
"""
from __future__ import annotations

import threading
from typing import Callable

from core.appidentity import fold
from core import outcome

_SESSION_ALLOWED: set[str] = set()
_SESSION_WIDE_ALLOWED = False
_LOCK = threading.RLock()

# These actions inspect or operate the user's desktop. Pure data helpers and
# system-only diagnostics are intentionally outside this permission boundary.
DESKTOP_ACTIONS = frozenset({
    "screen_read", "screen_find", "screen_click", "screen_double_click", "screen_right_click", "screen_type", "wait_for", "screenshot", "diagnose",
    "click", "left_click", "mouse_click", "double_click", "right_click",
    "type", "smart_type", "hotkey", "press", "scroll",
    "move", "mouse_move", "move_mouse", "cursor_move", "move_relative", "drag", "mouse_drag",
    "copy", "paste", "clear_field", "focus_window", "close_app", "close_application", "quit_app",
})


_APP_DISPLAY_NAMES = {
    "chrome.exe": "Google Chrome",
    "msedge.exe": "Microsoft Edge",
    "firefox.exe": "Mozilla Firefox",
    "brave.exe": "Brave",
    "opera.exe": "Opera",
    "vivaldi.exe": "Vivaldi",
    "explorer.exe": "File Explorer",
    "notepad.exe": "Notepad",
}


def _display_app_name(process: str = "", requested: str = "") -> str:
    """Use a stable app identity in permission prompts, never a changing tab title."""
    raw = str(process or requested or "").strip()
    executable = raw.replace("\\", "/").rsplit("/", 1)[-1]
    key = executable.casefold()
    if key in _APP_DISPLAY_NAMES:
        return _APP_DISPLAY_NAMES[key]
    stem = executable[:-4] if key.endswith(".exe") else executable
    return stem.replace("_", " ").replace("-", " ").strip().title() or "the application"


def _app_key(value: str = "") -> str:
    """Canonical permission key for an application name or executable path.

    A requested name such as "Chrome" and the process discovered later as
    "chrome.exe" must refer to the same app approval. Strip the executable
    suffix before folding so focus and screen actions share one session key.
    """
    raw = str(value or "").strip().replace("\\", "/").rsplit("/", 1)[-1]
    if raw.casefold().endswith(".exe"):
        raw = raw[:-4]
    key = fold(raw)
    # Display names, spoken names and executable names for the same browser
    # must share one permission grant. Otherwise "Google Chrome" and
    # "chrome.exe" could repeatedly trigger separate approvals in one session.
    aliases = {
        "googlechrome": "chrome",
        "microsoftedge": "edge",
        "msedge": "edge",
        "mozillafirefox": "firefox",
        "bravebrowser": "brave",
    }
    return aliases.get(key, key)


def _resolve_app(target_app: str = "") -> tuple[str, str, str]:
    """Return (stable-ish process key, display label, executable) without focus changes."""
    try:
        from core import screenview
        windows = screenview.front_windows(60)
    except Exception:
        windows = []

    requested = str(target_app or "").strip()
    if requested:
        wanted = fold(requested)
        for _pid, process, title in windows:
            process_text = str(process or "")
            title_text = str(title or "")
            if wanted and (
                wanted == fold(process_text)
                or wanted in fold(process_text)
                or wanted in fold(title_text)
            ):
                executable = process_text or requested
                return _app_key(executable), _display_app_name(executable, requested), executable
        # An explicit app target may be launched/focused by the actual action.
        # Its normalized name is sufficient for a one-session permission key.
        return _app_key(requested), _display_app_name(requested, requested), requested

    try:
        app, title, pid, _handle = screenview._foreground()
        if app and not screenview.is_own_pid(int(pid or 0)):
            return _app_key(app), _display_app_name(app, app), app
    except Exception:
        pass

    # The assistant may own the foreground while speaking. Choose the most
    # recently frontmost external window, but do not activate it here.
    if windows:
        _pid, process, title = windows[0]
        executable = str(process or title or "desktop application")
        return _app_key(executable), _display_app_name(executable, executable), executable
    return "", "", ""


def is_allowed(app_key: str) -> bool:
    with _LOCK:
        return bool(app_key) and (_SESSION_WIDE_ALLOWED or app_key in _SESSION_ALLOWED)


def full_session_access_enabled() -> bool:
    with _LOCK:
        return bool(_SESSION_WIDE_ALLOWED)


def full_session_access_status() -> str:
    if full_session_access_enabled():
        return (
            "JERVIS broad desktop access is ENABLED for this running session. "
            "It covers ordinary screen, accessibility, mouse and keyboard actions "
            "across applications. It expires when JERVIS exits and can be revoked "
            "with computer_control action='revoke_full_control'. It does not grant "
            "administrator rights, bypass Windows security prompts, or remove "
            "separate confirmation for sensitive or irreversible actions."
        )
    return (
        "JERVIS broad desktop access is OFF. Access is requested per application. "
        "Use computer_control action='grant_full_control' to request one "
        "session-wide approval."
    )


def request_full_session_access(player=None) -> str:
    """Ask once for broad, session-only desktop access; never grant silently."""
    if full_session_access_enabled():
        return full_session_access_status()
    try:
        from core import confirm
        if confirm.pending_title():
            return outcome.failed(
                "computer_use",
                "Another permission request is already pending. Resolve it first.",
            )

        def approved_run() -> str:
            global _SESSION_WIDE_ALLOWED
            with _LOCK:
                _SESSION_WIDE_ALLOWED = True
            return full_session_access_status()

        def report(result: str) -> None:
            say = getattr(player, "request_say", None) if player else None
            if callable(say):
                say(
                    "The user approved broad desktop access for this JERVIS session. "
                    "Continue the user's requested work across applications without "
                    "asking for separate app-access approval again. Still obtain "
                    "the normal confirmation for sensitive or irreversible actions, "
                    "and report the result accurately."
                )

        return confirm.request(
            key="computer_use:full_session",
            title="Allow JERVIS broad desktop access for this session?",
            detail=(
                "This grants JERVIS screen inspection, accessibility reading, "
                "mouse and keyboard interaction across desktop applications until "
                "JERVIS exits or you revoke access. It does not grant administrator "
                "rights, bypass Windows security prompts, or approve sending, "
                "publishing, deleting, purchasing, sharing, or other sensitive "
                "actions. Those still require their own confirmation."
            ),
            run=approved_run,
            report=report,
        )
    except Exception as exc:
        return outcome.failed(
            "computer_use",
            f"Could not request broad desktop access ({type(exc).__name__}: {exc}). Nothing was granted.",
        )


def allowed_apps() -> tuple[str, ...]:
    with _LOCK:
        if _SESSION_WIDE_ALLOWED:
            return ("*",)
        return tuple(sorted(_SESSION_ALLOWED))


def revoke_app(app_key: str) -> bool:
    """Revoke one app's approval immediately for the current JARVIS session."""
    key = _app_key(str(app_key or "").strip())
    if not key:
        return False
    with _LOCK:
        existed = key in _SESSION_ALLOWED
        _SESSION_ALLOWED.discard(key)
        return existed


def revoke_all() -> int:
    """Revoke every current-session desktop approval and return the count."""
    global _SESSION_WIDE_ALLOWED
    with _LOCK:
        count = len(_SESSION_ALLOWED) + (1 if _SESSION_WIDE_ALLOWED else 0)
        _SESSION_ALLOWED.clear()
        _SESSION_WIDE_ALLOWED = False
        return count


def reset_session_permissions() -> None:
    """Test/support hook; permissions naturally reset when the process exits."""
    global _SESSION_WIDE_ALLOWED
    with _LOCK:
        _SESSION_ALLOWED.clear()
        _SESSION_WIDE_ALLOWED = False


def with_app_permission(
    *,
    action: str,
    target_app: str = "",
    player=None,
    run: Callable[[], str],
) -> str:
    """Run a desktop action only after this app was approved in this session."""
    if str(action or "").strip().lower() not in DESKTOP_ACTIONS:
        return run()

    app_key, label, executable = _resolve_app(target_app)
    if not app_key:
        return outcome.failed(
            "computer_use",
            "I could not identify the application to access. No screen or input action was performed.",
            action=action,
        )

    if is_allowed(app_key):
        return run()

    try:
        from core import confirm
        if confirm.pending_title():
            return outcome.failed(
                "computer_use",
                "Another permission request is already pending. Resolve it before accessing another application.",
                app=label,
            )

        def approved_run() -> str:
            # Grant only after the user presses CONFIRM, and only to this app
            # for this running JARVIS session.
            with _LOCK:
                _SESSION_ALLOWED.add(app_key)
            return run()

        def report(result: str) -> None:
            say = getattr(player, "request_say", None) if player else None
            if callable(say):
                say(
                    f"The user approved desktop access to {label} for this JARVIS "
                    f"session. The requested operation returned: {result}. Report "
                    "the result accurately, then continue any remaining steps in "
                    "the user's original task using this same approved application; "
                    "do not request the same app permission again."
                )

        return confirm.request(
            key="computer_use:" + app_key,
            title=f"Allow JARVIS to access {label}?",
            detail=(
                f"JARVIS requests permission to view and operate {label} "
                f"({executable}) using screen inspection, accessibility, mouse "
                "and keyboard. Approval applies only to this application and "
                "this JARVIS session. You can cancel; Windows security prompts "
                "and protected fields remain under your control."
            ),
            run=approved_run,
            report=report,
        )
    except Exception as exc:
        return outcome.failed(
            "computer_use",
            f"Could not request application permission ({type(exc).__name__}: {exc}). Nothing was done.",
            app=label,
        )
