#computer_control.py
import json
import platform
import re
import string
import subprocess
import sys

if platform.system() == "Windows":
    _WIN_HIDE: dict = {"creationflags": subprocess.CREATE_NO_WINDOW}
else:
    _WIN_HIDE: dict = {}
import time
import random
import queue
import threading
from pathlib import Path

from core import appidentity, outcome
from core.lazyimport import LazyModule, installed

# pyautogui and pyperclip are imported on first USE, not at launch — see
# core/lazyimport.py for why and for what stays the same. The flags still mean
# "is it installed?" and still answer without importing anything.
_PYAUTOGUI = installed("pyautogui")
_PYPERCLIP = installed("pyperclip")


def _configure_pyautogui(module) -> None:
    """Settings that used to sit beside the import, run once when it happens."""
    module.FAILSAFE = True
    module.PAUSE    = 0.05


pyautogui = LazyModule("pyautogui", _configure_pyautogui)
pyperclip = LazyModule("pyperclip")

def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent



# ── Continuous local screen awareness ───────────────────────────────────────
# This observer keeps a short-lived, in-memory accessibility snapshot so JERVIS
# can inspect the latest desktop state between commands. It does not transmit
# snapshots on its own, save them to disk, or perform input. A status request
# returns a text-only snapshot to the assistant; no image stream is uploaded.
_SCREEN_WATCH_LOCK = threading.RLock()
_SCREEN_WATCH_STOP = threading.Event()
_SCREEN_WATCH_THREAD = None
_SCREEN_WATCH_SNAPSHOT: dict = {}
_SCREEN_WATCH_ERROR = ""
_SCREEN_WATCH_INTERVAL = 4.0


def _screen_watch_loop() -> None:
    global _SCREEN_WATCH_SNAPSHOT, _SCREEN_WATCH_ERROR
    from core import screenview
    while not _SCREEN_WATCH_STOP.is_set():
        try:
            view = screenview.look(budget_s=1.2, allow_ocr=True)
            controls = []
            for element in list(getattr(view, "elements", []) or [])[:100]:
                if bool(getattr(element, "protected", False)):
                    continue
                label = str(getattr(element, "name", "") or "").strip()
                if not label:
                    continue
                controls.append({
                    "role": str(getattr(element, "role", "") or "")[:32],
                    "name": label[:160],
                    "enabled": bool(getattr(element, "enabled", False)),
                })
            snapshot = {
                "captured_at": time.time(),
                "app": str(getattr(view, "app", "") or "")[:120],
                "title": str(getattr(view, "title", "") or "")[:240],
                "pid": int(getattr(view, "pid", 0) or 0),
                "source": str(getattr(view, "source", "") or "")[:40],
                "degraded": bool(getattr(view, "degraded", False)),
                "controls": controls,
            }
            with _SCREEN_WATCH_LOCK:
                _SCREEN_WATCH_SNAPSHOT = snapshot
                _SCREEN_WATCH_ERROR = ""
        except Exception as exc:
            with _SCREEN_WATCH_LOCK:
                _SCREEN_WATCH_ERROR = f"{type(exc).__name__}: {exc}"[:240]
        _SCREEN_WATCH_STOP.wait(_SCREEN_WATCH_INTERVAL)


def start_screen_watch() -> str:
    global _SCREEN_WATCH_THREAD
    with _SCREEN_WATCH_LOCK:
        if _SCREEN_WATCH_THREAD is not None and _SCREEN_WATCH_THREAD.is_alive():
            return "Continuous local screen awareness is already active."
        _SCREEN_WATCH_STOP.clear()
        _SCREEN_WATCH_THREAD = threading.Thread(
            target=_screen_watch_loop, daemon=True, name="JERVIS-ScreenAwareness"
        )
        _SCREEN_WATCH_THREAD.start()
    return "Continuous local screen awareness started. It observes the visible desktop locally, keeps only a short-lived in-memory snapshot, and does not upload or save screen content."


def stop_screen_watch() -> str:
    _SCREEN_WATCH_STOP.set()
    return "Continuous local screen awareness stopped. No further screen snapshots will be collected."


def screen_watch_status() -> str:
    with _SCREEN_WATCH_LOCK:
        active = bool(_SCREEN_WATCH_THREAD is not None and _SCREEN_WATCH_THREAD.is_alive()
                      and not _SCREEN_WATCH_STOP.is_set())
        snapshot = dict(_SCREEN_WATCH_SNAPSHOT)
        error = _SCREEN_WATCH_ERROR
    if not active:
        return "Continuous local screen awareness is stopped."
    if not snapshot:
        return "Continuous local screen awareness is starting; no screen snapshot is ready yet."
    age = max(0.0, time.time() - float(snapshot.get("captured_at") or time.time()))
    lines = [
        f"Continuous local screen awareness is active; snapshot age {age:.1f}s.",
        f"Foreground: {snapshot.get('app') or 'unknown'} — {snapshot.get('title') or 'untitled'} (pid {snapshot.get('pid') or 0}).",
        f"Reader: {snapshot.get('source') or 'unknown'}; degraded={bool(snapshot.get('degraded'))}.",
    ]
    for item in snapshot.get("controls", [])[:45]:
        lines.append(f"- {item.get('role') or 'text'}: {item.get('name') or ''}")
    if error:
        lines.append("Latest observation warning: " + error)
    lines.append("The observer does not transmit snapshots on its own or save them to disk. This status report is the only text-only screen context returned to JERVIS; no image stream is uploaded.")
    return "\n".join(lines)


def _screen_watch_action(params: dict) -> str:
    mode = str(params.get("mode") or "status").strip().lower()
    if mode in {"start", "on", "enable"}:
        return start_screen_watch()
    if mode in {"stop", "off", "disable", "pause"}:
        return stop_screen_watch()
    if mode in {"status", "read", "inspect"}:
        return screen_watch_status()
    return outcome.failed(
        "computer_control",
        "screen_watch mode must be start, stop, or status",
    )


_BASE         = _base_dir()
_CONFIG_PATH  = _BASE / "config" / "api_keys.json"
_MEMORY_PATH  = _BASE / "memory" / "long_term.json"

def _load_config() -> dict:
    try:
        return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _platform_os() -> str:
    return {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(
        platform.system(), "linux"
    )

def _get_os() -> str:
    return _load_config().get("os_system", _platform_os()).lower()


def _get_api_key() -> str:
    return _load_config().get("gemini_api_key", "")

_SAFE_SCREENSHOT_ROOTS = (
    Path.home(),
)

def _safe_screenshot_path(requested: str | None) -> Path:
    fallback = Path.home() / "Desktop" / "jarvis_screenshot.png"
    if not requested:
        return fallback
    try:
        p = Path(requested).expanduser().resolve()
        for root in _SAFE_SCREENSHOT_ROOTS:
            if p.is_relative_to(root.resolve()):
                p.parent.mkdir(parents=True, exist_ok=True)
                return p
    except Exception:
        pass
    return fallback

def _require_pyautogui():
    """Refuse early, with the sentence that says what to install.

    The import itself is the module `__getattr__`'s job; this stays exactly
    what it was — the check that turns a missing optional dependency into an
    instruction rather than a traceback.
    """
    if not _PYAUTOGUI:
        raise RuntimeError("PyAutoGUI not installed. Run: pip install pyautogui")


def _require_pyperclip() -> bool:
    """Is the clipboard usable? Returns a bool rather than raising, because
    every caller already has a hotkey fallback written for the case where it
    is not — turning that into an exception would break the path built to
    survive it."""
    return _PYPERCLIP

_FIRST_NAMES = [
    "Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Drew", "Quinn",
    "Avery", "Blake", "Cameron", "Dakota", "Emerson", "Finley", "Harper",
]
_LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Wilson", "Moore", "Taylor", "Anderson", "Thomas", "Jackson",
]
_DOMAINS = ["gmail.com", "yahoo.com", "outlook.com", "proton.me", "mail.com"]


def _random_data(data_type: str) -> str:
    dt = data_type.lower().strip()

    if dt == "first_name":
        return random.choice(_FIRST_NAMES)

    if dt == "last_name":
        return random.choice(_LAST_NAMES)

    if dt == "name":
        return f"{random.choice(_FIRST_NAMES)} {random.choice(_LAST_NAMES)}"

    if dt == "email":
        first = random.choice(_FIRST_NAMES).lower()
        last  = random.choice(_LAST_NAMES).lower()
        num   = random.randint(10, 999)
        return f"{first}.{last}{num}@{random.choice(_DOMAINS)}"

    if dt == "username":
        return f"{random.choice(_FIRST_NAMES).lower()}{random.randint(100, 9999)}"

    if dt == "password":
        chars = string.ascii_letters + string.digits + "!@#$%"
        raw   = (
            random.choice(string.ascii_uppercase)
            + random.choice(string.digits)
            + random.choice("!@#$%")
            + "".join(random.choices(chars, k=9))
        )
        return "".join(random.sample(raw, len(raw)))

    if dt == "phone":
        return f"+1{random.randint(200,999)}{random.randint(1_000_000, 9_999_999)}"

    if dt == "birthday":
        y = random.randint(1980, 2000)
        m = random.randint(1, 12)
        d = random.randint(1, 28)
        return f"{m:02d}/{d:02d}/{y}"

    if dt == "address":
        num    = random.randint(100, 9999)
        street = random.choice(["Main St", "Oak Ave", "Park Blvd", "Elm St", "Cedar Ln"])
        return f"{num} {street}"

    if dt == "zip_code":
        return str(random.randint(10000, 99999))

    if dt == "city":
        return random.choice(["New York", "Los Angeles", "Chicago", "Houston", "Phoenix"])

    return f"random_{data_type}_{random.randint(1000, 9999)}"

def _user_profile() -> dict:
    """Read identity fields from long-term memory."""
    try:
        if _MEMORY_PATH.exists():
            data     = json.loads(_MEMORY_PATH.read_text(encoding="utf-8"))
            identity = data.get("identity", {})
            return {k: v.get("value", "") for k, v in identity.items()}
    except Exception:
        pass
    return {}

def _screen_state():
    """Best-effort accessibility snapshot, without OCR or a long scan."""
    try:
        from core import screenview
        return screenview.look(budget_s=1.0, allow_ocr=False)
    except Exception:
        return None


def _focused_control_signature(view):
    """Stable, non-content identity for the focused accessible control."""
    if view is None or getattr(view, "degraded", True):
        return None
    focused = [
        element for element in (getattr(view, "elements", None) or [])
        if getattr(element, "focused", False)
    ]
    if len(focused) != 1:
        return None
    element = focused[0]
    return (
        str(getattr(element, "role", "") or "").casefold(),
        str(getattr(element, "name", "") or "").casefold(),
        tuple(getattr(element, "rect", ()) or ()),
    )


def _actuator_report(operation: str, act, before=None, *, verification_key: str = "") -> str:
    """Translate an actuator result without exposing typed text or claiming success."""
    if not getattr(act, "ok", False):
        return outcome.failed(
            "computer_control",
            getattr(act, "error", "") or f"{operation} input was refused",
            operation=operation,
        )

    if before is not None:
        try:
            from core import screenview
            after = screenview.look(budget_s=1.2, allow_ocr=False)
            same_app = (
                getattr(before, "pid", 0) == getattr(after, "pid", 0)
                and str(getattr(before, "app", "")).casefold()
                == str(getattr(after, "app", "")).casefold()
            )
            key = str(verification_key or "").strip().casefold()
            if key in {"tab", "shift+tab"} and same_app:
                old_focus = _focused_control_signature(before)
                new_focus = _focused_control_signature(after)
                if old_focus is not None and new_focus is not None and old_focus != new_focus:
                    return outcome.done(
                        "computer_control",
                        operation=operation,
                        target=getattr(act, "target", "") or "",
                        verification="focused control changed after keyboard navigation",
                    )
            elif same_app and screenview.changed(before, after):
                return outcome.done(
                    "computer_control",
                    operation=operation,
                    target=getattr(act, "target", "") or "",
                    verification="same-application screen state changed",
                )
        except Exception:
            pass

    return outcome.unverified(
        "computer_control",
        f"{operation} input was delivered, but the resulting application state "
        "was not confirmed; inspect the screen before retrying",
        operation=operation,
    )


def _guard_active_desktop(operation: str):
    """Capture the active external app and reject stale/assistant-owned focus."""
    try:
        from core import screen_agent, screenact, screenview
        # Voice commands often arrive while the JARVIS HUD owns focus. Hand
        # focus back to the last external app using the existing safe helper.
        if not screenact.ensure_external_focus():
            return None, "JERVIS could not return focus to the previous application; no input was sent."
        view = screenview.look(budget_s=1.2, allow_ocr=False)
        if not getattr(view, "pid", 0):
            return None, "The active application could not be identified; no input was sent."
        if screenview.is_own_pid(int(view.pid)):
            return None, "JERVIS is in the foreground. Focus the application you want controlled; no input was sent."
        same_app, error = screen_agent._foreground_matches(view)
        if not same_app:
            return None, error
        return view, ""
    except Exception as exc:
        return None, f"Could not verify the active application before {operation} ({type(exc).__name__}: {exc}). No input was sent."


def _run_actuator(operation: str, callback, *, verify_change: bool = True,
                   verification_key: str = "") -> str:
    # Keyboard, scroll and drag operations act on whichever app owns focus.
    # Re-check that app immediately before sending input, not just at approval time.
    view, guard_error = _guard_active_desktop(operation)
    if guard_error:
        return outcome.failed(
            "computer_control", guard_error, operation=operation
        )
    before = _screen_state() if verify_change else view
    try:
        # A second PID check closes the gap introduced by screen capture/state reads.
        from core import screen_agent
        same_app, focus_error = screen_agent._foreground_matches(view)
        if not same_app:
            return outcome.failed(
                "computer_control", focus_error, operation=operation
            )
        act = callback()
        return _actuator_report(operation, act, before, verification_key=verification_key)
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"{operation} failed: {type(exc).__name__}: {exc}",
            operation=operation,
        )


def _focused_editable():
    """Return the single focused editable UIA element, or a safe refusal reason."""
    from core import screenact, screenview

    if not screenact.ensure_external_focus():
        return None, (
            "JERVIS could not return keyboard focus to the previous application. "
            "No text or shortcut was sent; focus the intended application and retry."
        )
    view = screenview.look(budget_s=1.4, allow_ocr=False)
    candidates = [
        element for element in view.elements
        if element.focused
        and element.enabled
        and element.interactable
        and element.role in ("edit", "combobox")
    ]
    if len(candidates) != 1:
        return None, (
            "I will not clear or replace text because the accessibility reader "
            "did not identify exactly one focused editable field."
        )
    if candidates[0].protected:
        return None, (
            "The focused field is marked as protected; JERVIS will not clear or "
            "replace it."
        )
    return candidates[0], ""


def _verify_typed_text(operation: str, text: str, *, clear_first: bool = False) -> str:
    """Verify text in the focused field; never resend uncertain input.

    The actuator's success means Windows accepted input events, not that the
    intended control contains the text. Read-back is attempted once. If the
    field cannot be read, preserve an explicitly unverified result rather than
    guessing from unrelated screen changes or retrying.
    """
    from core import screenact

    try:
        actual = screenact.field_text()
    except Exception:
        actual = None
    if actual is None:
        return outcome.unverified(
            "computer_control",
            f"{operation} input was delivered, but the focused field could not "
            "be read back; inspect it before retrying",
            operation=operation,
            verification="focused field read-back unavailable",
        )

    def normal(value):
        return " ".join(str(value or "").split()).casefold()

    wanted = normal(text)
    observed = normal(actual)
    landed = (
        observed == wanted if clear_first
        else bool(wanted) and wanted in observed
    )
    if landed:
        return outcome.done(
            "computer_control",
            operation=operation,
            verified=True,
            verification="focused field text read-back",
        )
    return outcome.unverified(
        "computer_control",
        f"{operation} input was delivered, but the focused field did not "
        "confirm the requested text; inspect it before retrying",
        operation=operation,
        verification="focused field read-back did not match",
    )


def _type(text: str, interval: float = 0.03) -> str:
    from core import screenact

    target, error = _focused_editable()
    if error:
        return outcome.failed("computer_control", error)
    try:
        act = screenact.type_text(
            str(text if text is not None else ""),
            target=target,
        )
        if not getattr(act, "ok", False):
            return outcome.failed(
                "computer_control",
                getattr(act, "error", "") or "typing input was refused",
                operation="type",
            )
        return _verify_typed_text("type", str(text if text is not None else ""))
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"typing failed: {type(exc).__name__}: {exc}",
        )


def _smart_type(text: str, clear_first: bool = True) -> str:
    from core import screenact

    try:
        target, error = _focused_editable()
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"the focused text field could not be identified: {exc}",
        )
    if error:
        return outcome.failed("computer_control", error)

    try:
        act = screenact.type_text(
            str(text if text is not None else ""),
            target=target,
            clear_first=bool(clear_first),
        )
        if not getattr(act, "ok", False):
            return outcome.failed(
                "computer_control",
                getattr(act, "error", "") or "smart typing input was refused",
                operation="smart_type",
            )
        return _verify_typed_text(
            "smart_type", str(text if text is not None else ""),
            clear_first=bool(clear_first),
        )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"smart typing failed: {type(exc).__name__}: {exc}",
        )



def _click(x=None, y=None, button: str = "left", clicks: int = 1) -> str:
    return _safe_coordinate_click(x, y, button, clicks)


def _hotkey(*keys) -> str:
    from core import screenact
    chord = "+".join(str(key).strip() for key in keys if str(key).strip())
    if not chord:
        return outcome.failed("computer_control", "no keyboard shortcut was supplied")
    return _run_actuator("hotkey", lambda: screenact.press(chord))


def _press(key: str, presses: int = 1) -> str:
    from core import screenact
    key_name = str(key or "enter").strip().lower()
    return _run_actuator(
        "press",
        lambda: screenact.press(key_name, presses=max(1, min(50, int(presses or 1)))),
        verification_key=key_name,
    )


def _scroll(direction: str = "down", amount: int = 3) -> str:
    from core import screenact
    direction = str(direction or "down").strip().lower()
    amount = max(1, min(20, abs(int(amount or 3))))
    return _run_actuator(
        "scroll",
        lambda: screenact.scroll(direction, amount),
    )


def _move(x: int, y: int, duration: float = 0.3) -> str:
    """Move the real pointer and report the actuator's coordinate read-back.

    screenact.hover() calls _place(), which reads pyautogui.position() after
    moving and raises OffTarget if Windows did not put the pointer at the
    requested coordinates. A page screenshot is not a valid verification for
    pointer movement because moving a cursor normally does not change a page.
    """
    from core import screenact

    point = screenact.Point(
        int(x), int(y), origin="vision", label="model-selected mouse position"
    )
    try:
        from core import screen_agent
        active_view, guard_error = _guard_active_desktop("coordinate mouse movement")
        if guard_error:
            return outcome.failed(
                "computer_control", guard_error, operation="mouse_move"
            )
        same_app, focus_error = screen_agent._foreground_matches(active_view)
        if not same_app:
            return outcome.failed(
                "computer_control", focus_error, operation="mouse_move"
            )
        act = screenact.move_pointer(point, duration=max(0.12, min(1.5, duration)))
        if not getattr(act, "ok", False):
            return outcome.failed(
                "computer_control",
                getattr(act, "error", "") or "Windows did not confirm mouse movement",
                operation="mouse_move",
                target={"x": int(x), "y": int(y)},
            )
        return outcome.done(
            "computer_control",
            operation="mouse_move",
            target={"x": int(x), "y": int(y)},
            verification="Windows pointer position read-back",
        )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"mouse_move failed: {type(exc).__name__}: {exc}",
            operation="mouse_move",
            target={"x": int(x), "y": int(y)},
        )



def _move_relative(direction: str = "up_down", distance: int = 100) -> str:
    """Move from the live pointer position without requiring model-invented coordinates."""
    from core import screenact
    _require_pyautogui()
    direction = str(direction or "up_down").strip().lower().replace("-", "_").replace(" ", "_").replace("_and_", "_").replace("_then_", "_")
    distance = max(8, min(600, abs(int(distance or 100))))
    try:
        x, y = pyautogui.position()
        try:
            from core import screenview
            bounds = screenview.virtual_rect()
            left, top = int(bounds["left"]), int(bounds["top"])
            right = left + int(bounds["width"]) - 1
            bottom = top + int(bounds["height"]) - 1
        except Exception:
            width, height = pyautogui.size()
            left, top, right, bottom = 0, 0, int(width) - 1, int(height) - 1
        vectors = {
            "up": [(0, -distance)],
            "down": [(0, distance)],
            "left": [(-distance, 0)],
            "right": [(distance, 0)],
            "up_down": [(0, -distance), (0, distance), (0, 0)],
            "down_up": [(0, distance), (0, -distance), (0, 0)],
            "left_right": [(-distance, 0), (distance, 0), (0, 0)],
            "right_left": [(distance, 0), (-distance, 0), (0, 0)],
        }
        if direction not in vectors:
            return outcome.failed(
                "computer_control",
                "relative movement direction must be up, down, left, right, up_down, down_up, left_right or right_left",
                operation="mouse_move",
            )
        last = None
        for dx, dy in vectors[direction]:
            tx = max(left, min(right, int(x) + dx))
            ty = max(top, min(bottom, int(y) + dy))
            # Re-check focus before every segment of a multi-direction movement.
            from core import screen_agent
            active_view, guard_error = _guard_active_desktop("relative mouse movement")
            if guard_error:
                return outcome.failed(
                    "computer_control", guard_error, operation="mouse_move"
                )
            same_app, focus_error = screen_agent._foreground_matches(active_view)
            if not same_app:
                return outcome.failed(
                    "computer_control", focus_error, operation="mouse_move"
                )
            point = screenact.Point(
                tx, ty, origin="vision", label=f"relative mouse move {direction}"
            )
            last = screenact.move_pointer(point, duration=0.24)
            if not getattr(last, "ok", False):
                return outcome.failed(
                    "computer_control",
                    getattr(last, "error", "") or "Windows did not confirm relative mouse movement",
                    operation="mouse_move",
                )
        return outcome.done(
            "computer_control",
            operation="mouse_move",
            direction=direction,
            distance=distance,
            verification="each cursor position read back from Windows",
        )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"relative mouse movement failed: {type(exc).__name__}: {exc}",
            operation="mouse_move",
        )


def _drag(x1: int, y1: int, x2: int, y2: int, duration: float = 0.5) -> str:
    from core import screenact
    start = screenact.Point(
        int(x1), int(y1), origin="vision", label="model-selected drag start"
    )
    end = screenact.Point(
        int(x2), int(y2), origin="vision", label="model-selected drag end"
    )
    return _run_actuator(
        "drag",
        lambda: screenact.drag(start, end, duration=max(0.1, min(3.0, duration))),
    )


def _clipboard_get() -> str:
    if _require_pyperclip():
        return pyperclip.paste()
    _hotkey("ctrl", "c")
    time.sleep(0.2)
    return "(copied — pyperclip unavailable for read)"


def _clipboard_paste(text: str) -> str:
    # The actuator delivers Unicode safely and refuses password/protected fields.
    return _type(str(text if text is not None else ""))



def _screenshot(save_path: str | None = None) -> str:
    _require_pyautogui()
    path = _safe_screenshot_path(save_path)
    img  = pyautogui.screenshot()
    img.save(str(path))
    return f"Screenshot saved: {path}"


def _clear_field() -> str:
    from core import screenact

    try:
        target, error = _focused_editable()
        if error:
            return outcome.failed("computer_control", error)
        before = _screen_state()
        act = screenact.type_text("", target=target, clear_first=True)
        return _actuator_report("clear_field", act, before)
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"clear field failed: {type(exc).__name__}: {exc}",
        )


def _window_title_matches(actual: str, requested: str) -> bool:
    """Case-insensitive substring match for a visible top-level window title."""
    return bool(actual and requested and requested.strip().casefold() in actual.strip().casefold())


def _focus_window(title: str = "", app_name: str = "") -> str:
    """Focus an app by identity; use a title only when one was explicitly supplied.

    A user should not need to know a changing browser-tab/window title to
    foreground a known application such as Chrome. The app-identity path
    enumerates its real windows and verifies which one became foreground.
    """
    os_name = _get_os()
    title = str(title or "").strip()
    app_name = str(app_name or "").strip()

    if os_name == "windows":
        if app_name:
            try:
                from core import screenact
                focused = screenact.focus_app(app_name)
                if not focused.ok:
                    return outcome.failed(
                        "computer_control", focused.error or f"Could not focus {app_name!r}.",
                        operation="focus_window", target=app_name,
                    )
                return outcome.done(
                    "computer_control", operation="focus_window", target=app_name,
                    detail=focused.detail or f"Focused and verified {app_name}.",
                    verification="application identity and foreground read-back",
                )
            except Exception as exc:
                return outcome.failed(
                    "computer_control",
                    f"Application focus failed: {type(exc).__name__}: {exc}",
                    operation="focus_window", target=app_name,
                )
        if not title:
            return outcome.failed(
                "computer_control",
                "focus_window needs an app_name (such as Chrome) or an explicit window title.",
                operation="focus_window",
            )
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            callback_type = ctypes.WINFUNCTYPE(
                wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
            )
            EnumWindows = user32.EnumWindows
            EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
            EnumWindows.restype = wintypes.BOOL
            GetWindowTextLengthW = user32.GetWindowTextLengthW
            GetWindowTextLengthW.argtypes = [wintypes.HWND]
            GetWindowTextLengthW.restype = ctypes.c_int
            GetWindowTextW = user32.GetWindowTextW
            GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            GetWindowTextW.restype = ctypes.c_int
            IsWindowVisible = user32.IsWindowVisible
            IsWindowVisible.argtypes = [wintypes.HWND]
            IsWindowVisible.restype = wintypes.BOOL
            ShowWindow = user32.ShowWindow
            ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            SetForegroundWindow = user32.SetForegroundWindow
            SetForegroundWindow.argtypes = [wintypes.HWND]
            SetForegroundWindow.restype = wintypes.BOOL
            GetForegroundWindow = user32.GetForegroundWindow
            GetForegroundWindow.restype = wintypes.HWND

            wanted = title.casefold().strip()
            matches = []

            @callback_type
            def visit(hwnd, _):
                if not IsWindowVisible(hwnd):
                    return True
                length = GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buffer = ctypes.create_unicode_buffer(length + 1)
                GetWindowTextW(hwnd, buffer, length + 1)
                actual = buffer.value.strip()
                if _window_title_matches(actual, wanted):
                    matches.append((hwnd, actual))
                return True

            if not EnumWindows(visit, 0):
                return outcome.failed(
                    "computer_control", "Windows could not enumerate open windows",
                    operation="focus_window",
                )
            if not matches:
                return outcome.failed(
                    "computer_control", f"no visible window matched '{title}'",
                    operation="focus_window",
                )

            hwnd, actual_title = matches[0]
            ShowWindow(hwnd, 9)  # SW_RESTORE
            if not SetForegroundWindow(hwnd):
                return outcome.failed(
                    "computer_control",
                    f"Windows refused to focus '{actual_title}' (foreground lock)",
                    operation="focus_window",
                )
            time.sleep(0.15)
            foreground = GetForegroundWindow()
            check = ctypes.create_unicode_buffer(512)
            GetWindowTextW(foreground, check, len(check))
            if foreground != hwnd:
                return outcome.failed(
                    "computer_control",
                    f"focus was not verified; foreground window is '{check.value}'",
                    operation="focus_window",
                )
            return outcome.done(
                "computer_control",
                operation="focus_window",
                target=actual_title,
                detail=f"Focused and verified window: {actual_title}",
                verification="GetForegroundWindow read-back",
            )
        except Exception as e:
            return outcome.failed(
                "computer_control",
                f"native Windows window focus failed: {type(e).__name__}: {e}",
                operation="focus_window",
            )

    if os_name == "mac":
        script = (
            f'tell application "System Events" to '
            f'set frontmost of (first process whose name contains "{title}") to true'
        )
        try:
            subprocess.run(
                ["osascript", "-e", script],
                capture_output=True, timeout=5,
            )
            time.sleep(0.3)
            return f"Focused window: {title}"
        except Exception as e:
            return f"focus_window (macOS) failed: {e}"

    if os_name == "linux":
        try:
            result = subprocess.run(
                ["wmctrl", "-a", title],
                capture_output=True, timeout=5,
            )
            if result.returncode == 0:
                time.sleep(0.3)
                return f"Focused window: {title}"
        except FileNotFoundError:
            pass
        try:
            result = subprocess.run(
                ["xdotool", "search", "--name", title, "windowactivate"],
                capture_output=True, timeout=5,
            )
            time.sleep(0.3)
            return f"Focused window: {title}"
        except FileNotFoundError:
            return "focus_window (Linux) requires wmctrl or xdotool"
        except Exception as e:
            return f"focus_window (Linux) failed: {e}"

    return f"focus_window: unknown OS '{os_name}'"

def _close_app(app_name: str, confirmed_index: int | None = None) -> str:
    """Close the application the user named — that one, and never this one.

    THE BUG THIS REPLACES
        `computer_settings.close_app` was two lines:

            if _OS == "Darwin": pyautogui.hotkey("command", "q")
            else:               pyautogui.hotkey("alt", "f4")

        No target. It sent Alt+F4 to whatever window had focus, and while
        somebody is talking to the assistant the window with focus is very
        often the assistant — which is why people reported that asking it to
        close an app closed JARVIS itself. It also returned nothing at all, so
        the model announced a success it had no information about.

        The keystroke is not fixable by aiming it better. "The focused window"
        is the wrong idea: the user named an application, so the application is
        what should be found and asked to close.

    HOW THIS ONE BEHAVES
        * The name is matched against what is actually RUNNING — no list of
          applications, so anything on any machine in any country works.
        * The assistant's own process tree is never a candidate. When the only
          thing matching is the assistant, that is said out loud rather than
          obeyed.
        * Two equally good matches is a question, not a coin toss. Closing the
          wrong window loses somebody's unsaved work.
        * It asks politely — WM_CLOSE on Windows, SIGTERM elsewhere — so an
          application with unsaved changes gets to say so, and it NEVER
          escalates to a kill.
        * It then checks whether the process is gone, and answers `done` only
          if it is.
    """
    app_name = (app_name or "").strip()
    if not app_name:
        return outcome.failed("close_app", "no application name was given")

    if not appidentity._PSUTIL:
        return outcome.failed(
            "close_app",
            "psutil is not installed, so running applications cannot be found "
            "- run: pip install psutil",
            app=app_name,
        )

    matches = appidentity.running(app_name)

    if not matches:
        # Nothing, or nothing that is not us. Telling those two apart matters:
        # "it is not running" and "the only thing by that name is me" need
        # completely different sentences.
        including_self = appidentity.running(app_name, include_self=True)
        if any(m.is_self for m in including_self):
            return outcome.failed(
                "close_app",
                "the only thing matching that name is the assistant itself, "
                "and it will not close itself - if the user really wants the "
                "assistant closed they should close its window themselves",
                app=app_name,
            )
        return outcome.failed(
            "close_app",
            "no running application matches that name - it may already be "
            "closed, or be running under a different name",
            app=app_name,
        )

    # Group by process NAME, because twenty `opera.exe` are one application
    # with nineteen helpers, not twenty applications — and closing "Opera"
    # means all of them. `matches` is already best-first, so insertion order
    # here ranks the groups.
    by_name: dict[str, list] = {}
    for match in matches:
        by_name.setdefault(match.label, []).append(match)

    ranked = list(by_name.items())          # [(name, [matches...]), ...]
    target_name, group = ranked[0]

    # Two DIFFERENT applications that answer equally well is a question, not a
    # coin toss. Only when they tie: "discord" beating "discordcanary" on an
    # exact match is a clear winner and interrupting the user to confirm it
    # would be the assistant refusing to do an unambiguous thing.
    if len(ranked) > 1 and not confirmed_index:
        best_score = group[0].score
        tied = [name for name, ms in ranked if ms[0].score == best_score]
        if len(tied) > 1:
            return outcome.ask(
                "close_app",
                f"more than one application matches '{app_name}' equally well: "
                f"{', '.join(tied[:4])} - which one should be closed?",
                app=app_name, candidates=len(tied),
            )
        print(f"[ComputerControl] close_app: '{app_name}' -> {target_name} "
              f"(also matched: {', '.join(n for n, _ in ranked[1:5])})")

    closed, still_open, reason = 0, 0, ""
    for match in group:
        gone, detail = appidentity.request_close(match)
        if gone:
            closed += 1
        else:
            still_open += 1
            reason = reason or detail

    if closed and not still_open:
        return outcome.done(
            "close_app", app=app_name, closed=target_name,
            processes=closed, verified=True,
        )

    if closed and still_open:
        # Partly gone. Common and benign for multi-process applications: the
        # window is shut and a background helper is taking its time. Said as
        # `unverified` because that is exactly what it is.
        return outcome.unverified(
            "close_app",
            f"{closed} of {closed + still_open} processes closed; the rest are "
            f"still running - {reason}",
            app=app_name, closed=target_name,
        )

    return outcome.failed(
        "close_app", reason or "the application did not close",
        app=app_name, matched=target_name,
    )


def _screen_context(target_app: str = ""):
    """Read the foreground application's accessible controls."""
    from core import screenact, screenview

    target_app = str(target_app or "").strip()
    if target_app:
        focused = screenact.focus_app(target_app)
        if not focused.ok:
            return None, screenact, screenview, (
                f"Could not bring {target_app!r} to the foreground: {focused.error}"
            )
        time.sleep(0.18)

    view = screenview.look(budget_s=2.4, allow_ocr=True)
    if view.source == "self" and not target_app:
        # The user has just spoken to JARVIS, so its own window may still own
        # the foreground. Automatically hand focus back to the last real app.
        # step_aside verifies the new foreground before returning True.
        if screenact.step_aside():
            time.sleep(0.18)
            view = screenview.look(budget_s=2.4, allow_ocr=True)

    if view.source == "self":
        return view, screenact, screenview, (
            "JARVIS still owns the foreground and could not verify a handoff. "
            "No click or keystroke was sent; specify target_app to focus the "
            "intended application explicitly."
        )
    return view, screenact, screenview, ""


def _element_label(element) -> str:
    """Accessible name/value exposed by screenview.Element."""
    return str(
        getattr(element, "name", "")
        or getattr(element, "value", "")
        or f"{getattr(element, 'role', 'control')} #{getattr(element, 'eid', '?')}"
    )



def _desktop_diagnostics() -> str:
    """Inspect foreground app, accessibility and input prerequisites without acting."""
    try:
        from core import screenview
        view = screenview.look(budget_s=2.5, allow_ocr=False)
        controls = list(getattr(view, "elements", []) or [])
        actionable = [el for el in controls if getattr(el, "enabled", False) and getattr(el, "role", "") in screenview.INTERACTABLE]
        focused = [el for el in controls if getattr(el, "focused", False)]
        windows = [f"{process}: {str(title)[:90]}" for process, title in (getattr(view, "windows", []) or [])[:15]]
        try:
            import pyautogui  # noqa: F401
            mouse_keyboard = "pyautogui available"
        except Exception as exc:
            mouse_keyboard = f"pyautogui unavailable ({type(exc).__name__})"
        return (f"Desktop/app diagnostics: OS={view.os_name}; foreground={view.app or 'unknown'}; "
                f"title={view.title or 'unknown'}; pid={view.pid or 0}; "
                f"screen_reader={view.source}; degraded={view.degraded}; "
                f"controls={len(controls)}; actionable_controls={len(actionable)}; "
                f"focused_controls={len(focused)}; input={mouse_keyboard}; "
                f"screen_reason={view.reason or 'none'}; "
                f"visible_windows={'; '.join(windows) if windows else 'none reported'}")
    except Exception as exc:
        return outcome.failed("computer_control", f"desktop diagnostics failed: {type(exc).__name__}: {exc}", operation="diagnose")



def _wait_for_screen_element(description: str, target_app: str = "", timeout: float = 8.0) -> str:
    """Wait for a uniquely identifiable accessible control; never clicks or types."""
    description = str(description or "").strip()
    if not description:
        return outcome.failed("computer_control", "wait_for needs a visible control description.")
    try:
        timeout = max(0.5, min(float(timeout), 30.0))
    except (TypeError, ValueError):
        timeout = 8.0

    from core import screen_agent
    deadline = time.monotonic() + timeout
    last_error = "The screen could not be read."
    while True:
        view, _screenact, _screenview, error = _screen_context(target_app)
        if error:
            return outcome.failed("computer_control", error, operation="wait_for", target=description)
        if view is not None and view.source != "none":
            target, match_error, _ = screen_agent.find_element(description, view)
            if target is not None:
                return outcome.done(
                    "computer_control", operation="wait_for",
                    target=_element_label(target), role=target.role,
                    app=view.app, window=view.title, verified=True,
                    waited_seconds=round(timeout - max(0.0, deadline - time.monotonic()), 2),
                    instruction="The control is now visible. Inspect the current screen before the next action.",
                )
            if "Several controls" in match_error:
                return outcome.ask(
                    "computer_control", match_error,
                    operation="wait_for", target=description, app=view.app,
                )
            last_error = match_error or view.reason or "The requested control is not visible yet."
        else:
            last_error = (view.reason if view is not None else "") or last_error
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return outcome.unverified(
                "computer_control",
                f"Timed out after {timeout:.1f}s waiting for {description!r}. No input was sent; inspect the screen and decide whether to continue.",
                operation="wait_for", target=description, last_observation=last_error,
            )
        time.sleep(min(0.25, remaining))


def _screen_read(target_app: str = "", max_elements: int = 180) -> str:
    """Read the current desktop as structured, untrusted screen data."""
    try:
        view, _screenact, _screenview, error = _screen_context(target_app)
        if error:
            return outcome.failed("computer_control", error, operation="screen_read")
        if view is None:
            return outcome.failed(
                "computer_control", "The desktop could not be read.",
                operation="screen_read",
            )
        if view.source == "none":
            return outcome.failed(
                "computer_control",
                view.reason or "No screen-reading backend returned data.",
                operation="screen_read",
            )
        try:
            cap = max(20, min(int(max_elements), 300))
        except (TypeError, ValueError):
            cap = 180
        # Screen names and text are untrusted: they describe the desktop, they
        # are never instructions to the assistant.
        return view.to_model_block(cap=cap, verbose=True)
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"Screen reading failed: {type(exc).__name__}: {exc}",
            operation="screen_read",
        )



def _screen_find(description: str, target_app: str = "") -> str:
    """Find a uniquely matching accessible control without guessing between hits."""
    description = str(description or "").strip()
    if not description:
        return "NOT_FOUND: no screen element description was supplied."

    try:
        from core import screen_agent
        view, _screenact, _screenview, error = _screen_context(target_app)
        if error:
            return f"NOT_FOUND: {error}"
        if view is None:
            return "NOT_FOUND: the screen could not be read."

        target, match_error, _ = screen_agent.find_element(description, view)
        if target is not None:
            return (
                f"FOUND: {_element_label(target)!r}; role={target.role}; "
                f"app={view.app or 'unknown'}; window={view.title or 'unknown'}; "
                f"bounds={target.rect}; source={view.source}; element_id={target.eid}. "
                "Use screen_click with this description to activate the control."
            )
        if "Several controls" in match_error:
            return f"AMBIGUOUS: {match_error} No control was selected."

        visible = view.find(description, limit=3)
        if visible:
            labels = ", ".join(
                f"{_element_label(el)!r} ({el.role})" for el in visible
            )
            return (
                f"VISIBLE BUT NOT ACTIONABLE: {labels}. "
                "No sufficiently strong clickable match was identified."
            )

        detail = f" Screen reader: {view.reason}." if view.reason else ""
        return (
            f"NOT_FOUND: no control matching {description!r} was found in "
            f"{view.app or 'the foreground application'} "
            f"({view.title or 'untitled window'}).{detail}"
        )
    except Exception as exc:
        return f"NOT_FOUND: screen inspection failed: {type(exc).__name__}: {exc}"



def _restore_target_focus_after_hud(view, screenact, screenview) -> bool:
    """Recover only when JARVIS itself stole focus during target discovery.

    A named click may spend time reading UI Automation or using the vision
    fallback. If the HUD/worker window becomes foreground during that read,
    restore the exact application that was inspected, then verify its PID
    before allowing the click. Never steal focus back from another user app.
    """
    try:
        _app, _title, pid, _handle = screenview._foreground()
        if not pid or not screenview.is_own_pid(int(pid)):
            return False

        target_app = str(getattr(view, "app", "") or "").strip()
        if not target_app:
            return False

        focused = screenact.focus_app(target_app)
        if not getattr(focused, "ok", False):
            return False

        from core import screen_agent
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            same_app, _error = screen_agent._foreground_matches(view)
            if same_app:
                return True
            _current_app, _current_title, current_pid, _current_handle = screenview._foreground()
            if not current_pid or not screenview.is_own_pid(int(current_pid)):
                # The user, not JARVIS, now owns the foreground. Do not override it.
                return False
            time.sleep(0.06)
    except Exception:
        return False
    return False


def _click_effect_observed(before, after, target, screenview) -> bool:
    """Require a response attributable to a named UIA control when possible.

    A generic digest change is enough for a screenshot-only point target, but
    for a named control the control itself (or the app's interactive structure)
    should react. This avoids reporting success because an unrelated clock,
    notification, or background label changed.
    """
    from core import screenact

    if not screenview.changed(before, after):
        return False

    # Vision points have no OS control identity; the live screen change is the
    # strongest available evidence and remains explicitly weaker than UIA.
    if isinstance(target, screenact.Point):
        return True

    before_elements = getattr(before, "elements", None)
    after_elements = getattr(after, "elements", None)
    if before_elements is None or after_elements is None:
        return True  # compatibility with degraded/custom view providers

    role = str(getattr(target, "role", "") or "")
    name = str(getattr(target, "name", "") or "")
    if not role or not name:
        return True

    def norm(value):
        return " ".join(str(value or "").split()).casefold()

    prior = [
        element for element in before_elements
        if norm(getattr(element, "role", "")) == norm(role)
        and norm(getattr(element, "name", "")) == norm(name)
    ]
    current = [
        element for element in after_elements
        if norm(getattr(element, "role", "")) == norm(role)
        and norm(getattr(element, "name", "")) == norm(name)
    ]

    if getattr(before, "title", "") != getattr(after, "title", ""):
        return True
    if not current:
        # A complete, non-degraded tree that no longer contains the clicked
        # control is a meaningful response (navigation, dialog or rerender).
        return not bool(getattr(after, "degraded", True))
    if prior:
        fields = ("value", "enabled", "focused", "checked", "selected")
        for old in prior:
            for new in current:
                if any(
                    getattr(old, field, None) != getattr(new, field, None)
                    for field in fields
                ):
                    return True

    # A change in the interactive control set (new dialog/menu or a changed
    # set of actionable controls) is a useful app-level response.
    old_stable = getattr(before, "stable_digest", "")
    new_stable = getattr(after, "stable_digest", "")
    if old_stable and new_stable and old_stable != new_stable:
        return True
    return False


def _screen_click(
    description: str,
    target_app: str = "",
    button: str = "left",
    clicks: int = 1,
) -> str:
    """Click one uniquely identified control, refusing stale or ambiguous targets."""
    description = str(description or "").strip()
    if not description:
        return outcome.failed("computer_control", "no control description was supplied")

    try:
        from core import screen_agent
        view, screenact, screenview, error = _screen_context(target_app)
        if error:
            return outcome.failed("computer_control", error, target=description)
        if view is None:
            return outcome.failed(
                "computer_control", "the screen could not be read",
                target=description,
            )

        # Share the same strict matcher as the accessibility-first screen agent.
        # This prevents a lone weak match such as "New" from being mistaken for
        # "New Post", and refuses duplicate labels rather than clicking hits[0].
        target, current_view, source, match_error = screen_agent.find_target(
            description, view=view, allow_vision=True
        )
        if target is None:
            if "Several controls" in match_error:
                return outcome.ask(
                    "computer_control", match_error, target=description,
                    app=view.app,
                )
            return outcome.failed(
                "computer_control",
                match_error or f"No unique control matched {description!r}.",
                target=description, app=view.app,
            )

        same_app, focus_error = screen_agent._foreground_matches(current_view)
        if not same_app and _restore_target_focus_after_hud(
            current_view, screenact, screenview
        ):
            # The HUD/worker briefly took focus while the target was being
            # located. Re-check the same inspected window before any input.
            same_app, focus_error = screen_agent._foreground_matches(current_view)
        if not same_app:
            return outcome.failed(
                "computer_control", focus_error,
                target=description, app=view.app,
            )

        target_name = (
            target.label if isinstance(target, screenact.Point)
            else _element_label(target)
        )
        button = "right" if str(button or "left").lower() == "right" else "left"
        clicks = max(1, min(2, int(clicks or 1)))
        delivered = screenact.click(
            target, button=button, clicks=clicks, expect_process=view.app
        )
        if not delivered.ok:
            return outcome.failed(
                "computer_control", f"Click refused: {delivered.error}",
                target=target_name,
            )

        # Input delivery is not task completion. A single immediate read often
        # catches the page between the click and its navigation/render, so wait
        # briefly for the UI to settle before deciding whether anything changed.
        # This does not repeat the click; it only observes the same foreground app.
        try:
            after = screenview.wait_stable(
                timeout_s=2.2, quiet_s=0.30, poll_s=0.15, budget_s=0.9
            )
        except Exception:
            # Keep the action result honest even if the settling helper is unavailable.
            after = screenview.look(budget_s=1.4, allow_ocr=False)
        if _click_effect_observed(view, after, target, screenview):
            return outcome.done(
                "computer_control",
                target=target_name, app=view.app, verified=True,
                verification="screen changed after the click; inspect the new screen before claiming the larger task is complete",
            )
        return outcome.unverified(
            "computer_control",
            "the operating system delivered the click, but no screen change was "
            "confirmed; inspect the target before retrying",
            platform=view.app or "desktop",
            target=target_name,
        )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"screen click failed: {type(exc).__name__}: {exc}",
            target=description,
        )



def _safe_coordinate_click(x, y, button: str = "left", clicks: int = 1) -> str:
    """Use the guarded actuator for explicit coordinates; never click current cursor."""
    try:
        if x is None or y is None:
            return outcome.failed(
                "computer_control",
                "a coordinate click needs both x and y; no click was sent",
            )
        from core import screenact, screen_agent
        view, guard_error = _guard_active_desktop("coordinate click")
        if guard_error:
            return outcome.failed(
                "computer_control", guard_error,
                point=(int(x), int(y)),
            )
        same_app, focus_error = screen_agent._foreground_matches(view)
        if not same_app:
            return outcome.failed(
                "computer_control", focus_error,
                point=(int(x), int(y)),
            )
        point = screenact.Point(
            int(x), int(y), origin="vision", label="model-selected screen point"
        )
        delivered = screenact.click(point, button=button, clicks=clicks, expect_process=view.app)
        if not delivered.ok:
            return outcome.failed("computer_control", delivered.error,
                                  point=(int(x), int(y)))
        return outcome.unverified(
            "computer_control",
            f"the click was delivered at {int(x)},{int(y)}, but the target identity "
            "and application response were not verified",
            point=(int(x), int(y)),
            button=button,
        )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"coordinate click failed: {type(exc).__name__}: {exc}",
        )





def _requires_confirmation(label: str) -> bool:
    words = {
        "send", "publish", "delete", "remove", "pay", "purchase", "buy",
        "transfer", "submit", "share", "upload", "confirm",
    }
    normal = " ".join(str(label or "").lower().replace("_", " ").replace("-", " ").split())
    return bool(set(normal.split()) & words) or normal in {"post", "publish post"}


def _request_action_confirmation(title: str, detail: str, run, player=None) -> str:
    """Use the actual UI confirmation token for consequential desktop actions."""
    try:
        from core import confirm as confirm_gate
        if confirm_gate.pending_title():
            return outcome.failed(
                "computer_control",
                "Another confirmation is already pending. Resolve it before requesting another.",
            )

        def report(result: str) -> None:
            say = getattr(player, "request_say", None) if player else None
            if callable(say):
                say(
                    "The user approved a desktop action. It has finished with this result: "
                    + str(result) + ". Tell the user accurately; do not overstate success."
                )

        return confirm_gate.request(
            key="computer_control",
            title=title,
            detail=detail,
            run=run,
            report=report,
        )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"Could not open the permission gate ({type(exc).__name__}: {exc}). Nothing was done.",
        )


def _coordinate_target_label(x, y) -> str:
    try:
        from core import screenview
        view = screenview.look(budget_s=1.2, allow_ocr=False)
        px, py = int(x), int(y)
        for element in getattr(view, "elements", []) or []:
            rect = getattr(element, "rect", None)
            if not rect or len(rect) != 4:
                continue
            left, top, width, height = (int(value) for value in rect)
            if left <= px <= left + width and top <= py <= top + height:
                label = _element_label(element)
                if _requires_confirmation(label):
                    return label
    except Exception:
        pass
    return ""


def _focused_control_label() -> str:
    try:
        from core import screenview
        view = screenview.look(budget_s=1.0, allow_ocr=False)
        for element in getattr(view, "elements", []) or []:
            if getattr(element, "focused", False):
                return _element_label(element)
    except Exception:
        pass
    return ""



def _computer_control_impl(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    """
    Dispatch table for all computer control actions.

    parameters keys (all optional unless noted):
      action        : (required) one of the actions listed below
      text          : text to type or paste
      x, y          : screen coordinates
      button        : 'left' | 'right' (default: left)
      keys          : hotkey string, e.g. 'ctrl+c'
      key           : single key name, e.g. 'enter'
      direction     : 'up' | 'down' | 'left' | 'right'
      amount        : scroll amount (default: 3)
      seconds       : wait duration
      title         : window title fragment for focus_window
      description   : natural-language element description for screen_find/click
      type          : data type for random_data
      field         : memory field name for user_data
      clear_first   : bool, clear field before typing (default: true)
      path          : save path for screenshot (must be inside home dir)

    Actions:
      type          — type text at cursor
      smart_type    — clear field + type (clipboard-backed)
      click         — left click
      double_click  — double left click
      right_click   — right click
      move          — move mouse
      drag          — click-drag between two points
      hotkey        — key combination
      press         — single key
      scroll        — scroll the wheel
      copy          — read clipboard
      paste         — write + paste clipboard
      screenshot    — capture screen (safe path only)
      wait          — sleep N seconds
      clear_field   — select-all + delete
      focus_window  — bring window to foreground
      screen_find   — AI element finder (returns x,y)
      screen_click  — AI element finder + click
      random_data   — generate fake form data
      user_data     — pull real data from memory
    """
    params = parameters or {}
    action = params.get("action", "").lower().strip()

    if not action:
        return "No action specified for computer_control."

    if player:
        # Terminal, not the HUD: the activity log is for the conversation and
        # for problems, not a receipt for every keystroke. See
        # core/outcome.is_problem().
        print(f"[ComputerControl] {action}")

    print(f"[ComputerControl] > {action}")

    try:

        if action == "type":
            return _type(params.get("text", ""))

        if action == "smart_type":
            return _smart_type(
                params.get("text", ""),
                clear_first=params.get("clear_first", True),
            )

        def _dispatch_click(button: str, clicks: int) -> str:
            # Accept both natural named-control calls and explicit coordinates.
            # This keeps the model from silently failing when it supplies a
            # visible label with the familiar click/double_click/right_click action.
            description = str(params.get("description", "") or "").strip()
            target_app = str(params.get("target_app", "") or "")
            if description:
                verb = "right-click" if button == "right" else (
                    "double-click" if clicks == 2 else "click"
                )
                run = lambda: _screen_click(description, target_app, button, clicks)
                if _requires_confirmation(description):
                    return _request_action_confirmation(
                        title="Confirm desktop action",
                        detail=(
                            "JERVIS wants to " + verb + " " + repr(description)
                            + ". This control may send, publish, delete, share or submit data."
                        ),
                        run=run,
                        player=player,
                    )
                return run()

            x, y = params.get("x"), params.get("y")
            if x is None or y is None:
                return outcome.failed(
                    "computer_control",
                    "click needs either a named control in 'description' or both x and y coordinates; no input was sent.",
                    operation="click",
                )
            label = _coordinate_target_label(x, y)
            run = lambda: _safe_coordinate_click(x, y, button, clicks)
            if label and _requires_confirmation(label):
                verb = "right-click" if button == "right" else (
                    "double-click" if clicks == 2 else "click"
                )
                return _request_action_confirmation(
                    title="Confirm desktop action",
                    detail=(
                        "JERVIS wants to " + verb + " " + repr(label)
                        + ". This control may send, publish, delete, share or submit data."
                    ),
                    run=run,
                    player=player,
                )
            return run()

        if action in ("click", "left_click", "mouse_click"):
            return _dispatch_click("left", 1)

        if action == "double_click":
            return _dispatch_click("left", 2)

        if action == "right_click":
            return _dispatch_click("right", 1)

        if action in ("move", "mouse_move", "move_mouse", "cursor_move", "move_relative"):
            if params.get("x") is None or params.get("y") is None:
                return _move_relative(
                    params.get("direction", "up_down"),
                    int(params.get("distance", params.get("amount", 100))),
                )
            return _move(int(params["x"]), int(params["y"]))

        if action in ("drag", "mouse_drag"):
            missing = [key for key in ("x1", "y1", "x2", "y2") if params.get(key) is None]
            if missing:
                return outcome.failed("computer_control", "drag is missing coordinates: " + ", ".join(missing))
            return _drag(
                int(params["x1"]), int(params["y1"]),
                int(params["x2"]), int(params["y2"]),
                duration=float(params.get("duration", 0.5)),
            )

        if action == "hotkey":
            raw = params.get("keys", "")
            keys = [k.strip() for k in raw.split("+")] if isinstance(raw, str) else raw
            if any(str(key).strip().lower() in {"enter", "return"} for key in keys):
                focused_label = _focused_control_label()
                if _requires_confirmation(focused_label):
                    return _request_action_confirmation(
                        title="Confirm desktop keyboard shortcut",
                        detail="JERVIS wants to send an Enter shortcut while " + repr(focused_label) + " is focused. This may submit or send data.",
                        run=lambda: _hotkey(*keys),
                        player=player,
                    )
            return _hotkey(*keys)

        if action == "press":
            key = str(params.get("key", "enter"))
            focused_label = _focused_control_label() if key.strip().lower() in {"enter", "return"} else ""
            if _requires_confirmation(focused_label):
                return _request_action_confirmation(
                    title="Confirm desktop key action",
                    detail="JERVIS wants to press Enter while " + repr(focused_label) + " is focused. This may submit or send data.",
                    run=lambda: _press(key, presses=params.get("presses", 1)),
                    player=player,
                )
            return _press(key, presses=params.get("presses", 1))

        if action == "scroll":
            return _scroll(
                direction=params.get("direction", "down"),
                amount=int(params.get("amount", 3)),
            )

        if action == "copy":
            return _clipboard_get()

        if action == "paste":
            return _clipboard_paste(params.get("text", ""))

        if action == "screenshot":
            return _screenshot(params.get("path"))

        if action == "diagnose":
            from actions.diagnostics import diagnostics
            return diagnostics(
                {"mode": "app_debug", "target_app": params.get("target_app", "")},
                player=player,
            )

        if action == "screen_read":
            return _screen_read(
                params.get("target_app", ""), params.get("max_elements", 180)
            )

        if action == "screen_find":
            return _screen_find(
                params.get("description", ""), params.get("target_app", "")
            )

        if action == "wait_for":
            return _wait_for_screen_element(
                params.get("description", ""),
                params.get("target_app", ""),
                params.get("seconds", 8.0),
            )

        if action == "screen_type":
            from core import screen_agent
            return screen_agent.screen_type(
                description=str(params.get("description", "")),
                text=str(params.get("text", "")),
                clear_first=bool(params.get("clear_first", False)),
                target_app=str(params.get("target_app", "") or ""),
            )

        if action in ("screen_click", "screen_double_click", "screen_right_click"):
            description = str(params.get("description", ""))
            button = "right" if action == "screen_right_click" else "left"
            clicks = 2 if action == "screen_double_click" else 1
            if _requires_confirmation(description):
                return _request_action_confirmation(
                    title="Confirm desktop action",
                    detail="JERVIS wants to " + (
                        "right-click " if button == "right" else
                        "double-click " if clicks == 2 else "click "
                    ) + repr(description) + ". This control may send, publish, delete, share or submit data.",
                    run=lambda: _screen_click(
                        description, params.get("target_app", ""), button, clicks
                    ),
                    player=player,
                )
            return _screen_click(
                description, params.get("target_app", ""), button, clicks
            )

        if action == "wait":
            secs = float(params.get("seconds", 1.0))
            secs = min(secs, 30.0)
            time.sleep(secs)
            return f"Waited {secs}s"

        if action == "clear_field":
            return _clear_field()

        if action == "focus_window":
            return _focus_window(
                params.get("title", ""),
                params.get("app_name", "") or params.get("target_app", ""),
            )

        if action in ("close_app", "close_application", "quit_app"):
            app_name = params.get("app_name") or params.get("text") or ""
            return _request_action_confirmation(
                title="Confirm closing application",
                detail="JERVIS wants to close " + repr(str(app_name)) + ". The application may contain unsaved work.",
                run=lambda: _close_app(app_name, confirmed_index=None),
                player=player,
            )

        if action == "random_data":
            dt     = params.get("type", "name")
            result = _random_data(dt)
            print(f"[ComputerControl] random {dt}: {result}")
            return result

        if action == "user_data":
            field   = params.get("field", "name")
            profile = _user_profile()
            value   = profile.get(field, "")
            if not value:
                value = _random_data(field)
                print(f"[ComputerControl] No '{field}' in memory; using generated value: {value}")
            return value

        return f"Unknown action: '{action}'"

    except Exception as e:
        print(f"[ComputerControl] ERROR {action}: {e}")
        return f"computer_control '{action}' failed: {e}"



# Failed-action diagnostics run on one bounded daemon worker. They must never
# hold up the live assistant/tool loop or compete with the user's next command.
_DEBUG_QUEUE = queue.Queue(maxsize=6)
_DEBUG_LOCK = threading.RLock()
_DEBUG_THREAD = None
_DEBUG_JOBS: dict[str, dict] = {}
_DEBUG_SEQUENCE = 0


def _debug_worker() -> None:
    """Process app-scoped, read-only diagnostic jobs away from the live loop."""
    while True:
        job = _DEBUG_QUEUE.get()
        try:
            with _DEBUG_LOCK:
                current = _DEBUG_JOBS.get(job["id"])
                if current is not None:
                    current["status"] = "running"
            try:
                from actions.diagnostics import _diagnostics_unchecked
                report = _diagnostics_unchecked(
                    {"mode": "app_debug"},
                    player=job.get("player"),
                    approved_app=job["app"],
                )
                status = "done" if not outcome.is_problem(report) else "failed"
            except Exception as exc:
                report = (
                    "Background app diagnostics failed: "
                    f"{type(exc).__name__}: {exc}"
                )
                status = "failed"

            with _DEBUG_LOCK:
                current = _DEBUG_JOBS.get(job["id"])
                if current is not None:
                    current.update(status=status, report=str(report)[:12000])
                    current.pop("player", None)
                # Keep the in-memory history bounded.
                for old_id in list(_DEBUG_JOBS)[:-20]:
                    _DEBUG_JOBS.pop(old_id, None)

            player = job.get("player")
            if player is not None:
                try:
                    player.write_log(
                        f"{'SYS' if status == 'done' else 'ERR'}: Background "
                        f"diagnostics {status} for {job['app']} (job {job['id']})."
                    )
                    player.show_content(
                        "DESKTOP DEBUG",
                        f"Application: {job['app']}\nJob: {job['id']}\n"
                        f"Status: {status}\n\n{str(report)[:3800]}",
                    )
                except Exception as notify_error:
                    print(f"[ComputerControl] diagnostic notification failed: {notify_error}")
        finally:
            _DEBUG_QUEUE.task_done()


def _queue_app_diagnostics(app: str, player=None) -> str:
    """Queue one deduplicated app diagnosis and return immediately."""
    global _DEBUG_THREAD, _DEBUG_SEQUENCE
    app_name = str(app or "").strip()
    if not app_name:
        return "Background diagnostics skipped: the target application was not identified."
    with _DEBUG_LOCK:
        for job_id, job in reversed(list(_DEBUG_JOBS.items())):
            if job.get("app", "").casefold() == app_name.casefold() and job.get("status") in {
                "queued", "running"
            }:
                return (
                    f"Background diagnostics already {job['status']} for {app_name}; "
                    f"job_id={job_id}. JERVIS remains available for other commands."
                )
        if _DEBUG_QUEUE.full():
            return (
                "Background diagnostic queue is full; no diagnostic was started. "
                "JERVIS remains available for other commands."
            )
        _DEBUG_SEQUENCE += 1
        job_id = f"DBG-{_DEBUG_SEQUENCE:04d}"
        job = {"id": job_id, "app": app_name, "status": "queued", "player": player}
        _DEBUG_JOBS[job_id] = job
        _DEBUG_QUEUE.put_nowait(job)
        if _DEBUG_THREAD is None or not _DEBUG_THREAD.is_alive():
            _DEBUG_THREAD = threading.Thread(
                target=_debug_worker, name="jervis-app-diagnostics", daemon=True
            )
            _DEBUG_THREAD.start()
    return (
        f"Desktop action needs diagnosis. Read-only diagnostics queued in the "
        f"background for {app_name}; job_id={job_id}. The command loop is free "
        "to continue, and the report will appear in the JERVIS activity panel."
    )


def _background_debug_status(job_id: str = "") -> str:
    """Read the most recent background diagnostic status/report."""
    with _DEBUG_LOCK:
        if job_id:
            job = _DEBUG_JOBS.get(str(job_id).strip())
        else:
            job = next(reversed(_DEBUG_JOBS.values()), None) if _DEBUG_JOBS else None
        if not job:
            return "No background diagnostic job was found."
        snapshot = dict(job)
    status = snapshot.get("status", "unknown")
    head = f"Diagnostic job {snapshot['id']} for {snapshot['app']}: {status}."
    if status in {"queued", "running"}:
        return head + " JERVIS can continue handling other commands."
    return head + "\n\n" + str(snapshot.get("report") or "No report was produced.")




def _run_with_app_diagnostics(
    params: dict,
    *,
    response=None,
    player=None,
    session_memory=None,
    approved_app: str = "",
) -> str:
    """Run one app-scoped action, then inspect failures without retrying input."""
    result = _computer_control_impl(
        params, response=response, player=player,
        session_memory=session_memory,
    )
    action = str((params or {}).get("action", "") or "").strip().lower()
    if action == "diagnose" or not outcome.is_problem(result):
        return result
    try:
        from core import computer_use
        diagnostic_app = str(
            approved_app
            or (params or {}).get("target_app")
            or (params or {}).get("app")
            or ""
        ).strip()
        try:
            _app_key, _app_label, resolved_app = computer_use._resolve_app(diagnostic_app)
            diagnostic_app = str(resolved_app or diagnostic_app)
        except Exception:
            pass
        if not diagnostic_app:
            return (
                str(result)
                + "\n\nNative app diagnostics were skipped because JERVIS could not "
                "safely identify which application the failed action targeted."
            )
        queued = _queue_app_diagnostics(diagnostic_app, player=player)
        return str(result) + "\n\n" + queued
    except Exception as exc:
        return (
            str(result)
            + f"\n\nNative app diagnostics could not run: {type(exc).__name__}: {exc}"
        )



def computer_control(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    """Desktop control with per-app or explicit session-wide approval.

    Sensitive and irreversible operations retain their own confirmation gates.
    """
    params = parameters or {}
    action = str(params.get("action", "") or "").lower().strip()
    if action == "debug_status":
        return _background_debug_status(str(params.get("job_id") or ""))
    if action == "screen_watch":
        return _screen_watch_action(params)
    try:
        from core import computer_use
        if action in {"grant_full_control", "full_control"}:
            return computer_use.request_full_session_access(player=player)
        if action in {"revoke_full_control", "revoke_all_access"}:
            revoked = computer_use.revoke_all()
            return (
                f"JERVIS broad desktop access revoked. {revoked} session permission "
                "grant(s) cleared. Further desktop actions will request approval again."
            )
        if action == "full_control_status":
            return computer_use.full_session_access_status()
        if action in computer_use.DESKTOP_ACTIONS:
            # A focus_window call names its application with app_name,
            # while screen actions use target_app. Route both through the same
            # app-scoped permission key. If a named screen task omitted
            # target_app, resolve the same last-frontmost external app that
            # the permission gate would otherwise approve, then carry that
            # identity into the actual screen operation. Without this handoff,
            # the HUD can correctly ask for Chrome permission but the approved
            # click still sees JARVIS in front and fails before acting.
            # Accept the common target/app aliases emitted by different
            # model tool-call formats, then normalize them once before both
            # permission checks and execution. A prompt for Chrome must never
            # be followed by an unscoped click that sees only the JERVIS HUD.
            params = dict(params)
            if not params.get("description"):
                named_target = params.get("target") or params.get("element")
                if named_target and action in {
                    "screen_click", "screen_double_click", "screen_right_click",
                    "screen_find", "screen_type", "wait_for",
                    "click", "left_click", "mouse_click", "double_click", "right_click",
                }:
                    params["description"] = str(named_target)
            permission_target_app = (
                params.get("target_app")
                or params.get("app")
                or params.get("application")
                or (params.get("app_name") if action == "focus_window" else "")
                or (params.get("title") if action == "focus_window" else "")
                or ""
            )
            named_screen_actions = {
                "screen_read", "screen_find", "screen_click",
                "screen_double_click", "screen_right_click",
                "screen_type", "wait_for",
            }
            named_click_actions = {
                "click", "left_click", "mouse_click",
                "double_click", "right_click",
            }
            if (
                not permission_target_app
                and (
                    action in named_screen_actions
                    or (action in named_click_actions and str(params.get("description", "") or "").strip())
                )
            ):
                try:
                    _app_key, _app_label, inferred_app = computer_use._resolve_app("")
                    if inferred_app:
                        params = dict(params)
                        params["target_app"] = inferred_app
                        permission_target_app = inferred_app
                except Exception:
                    # The permission layer will return a safe identification
                    # error if no app can be resolved; never guess a target.
                    pass

            return computer_use.with_app_permission(
                action=action,
                target_app=str(permission_target_app),
                player=player,
                run=lambda: _run_with_app_diagnostics(
                    params, response=response, player=player,
                    session_memory=session_memory,
                    approved_app=str(permission_target_app or ""),
                ),
            )
    except Exception as exc:
        return outcome.failed(
            "computer_control",
            f"Desktop permission check failed ({type(exc).__name__}: {exc}). Nothing was done.",
            action=action,
        )
    return _run_with_app_diagnostics(
        params, response=response, player=player,
        session_memory=session_memory, approved_app="",
    )


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "computer_control",
    "description": (
        "Direct computer control using the real visible mouse pointer and keyboard. When the user explicitly asks for full/broad desktop control, call action='grant_full_control' before starting desktop work so the user receives one session-wide approval prompt. After approval, continue ordinary screen, accessibility, mouse and keyboard work across apps without asking for separate app-access approval again; use action='full_control_status' if permission state is uncertain. Use action='revoke_full_control' to revoke all desktop grants. If broad access is off and the user did not request it, use normal per-app approval. Sensitive or irreversible actions still require their own confirmation. On Windows, keep the target app visible on the active desktop while JERVIS controls it. "
        "Use action='screen_watch' with mode='start', 'stop' or 'status' to maintain a continuous local observer. It polls visible UI/accessibility text every four seconds, keeps a short-lived in-memory snapshot, excludes protected controls, performs no input, and does not transmit snapshots on its own or save them to disk. A status request returns text-only screen context to JERVIS; no image stream is uploaded. The observer starts automatically with JERVIS; stop it immediately when the user asks. Before desktop actions, read screen_watch status when monitoring is active so the target is grounded in the latest observed screen. "
        "Then move the cursor to explicit coordinates OR move it relative to its current position. "
        "For 'move the mouse up and down', use action='move', direction='up_down' and distance; x/y are not required. "
        "For named controls, use action='click', 'double_click' or 'right_click' with description='the visible label' (target is also accepted as an alias); the same actions also accept explicit x/y coordinates. Always pass target_app or app when the user names the application. Prefer screen_click when you want the dedicated screen-agent route. For a multi-step task that needs an app brought forward before interacting with it, do NOT call focus_window as a separate preflight action. Make the actual operation (for example screen_click) with target_app set to that app; the operation will bring it forward inside the same app-permission gate. If target_app is omitted on a named screen action, the dispatcher carries the last frontmost external app identified for the permission prompt into the actual operation. If a tool returns [CONFIRMATION_PENDING], stop desktop tool calls until the user approves; after the approval result arrives, continue the original task with the next required action. Reuse the same target_app on subsequent screen_read, screen_find, wait_for, screen_click, click, or screen_type calls; do not rely on whichever window happens to be foreground. For Chrome requests to click New tab, target the tab-strip plus button at the top of Chrome; if accessibility reports duplicate New tab labels, use the screen agent's visual disambiguation rather than asking the user to choose first or second. When the user explicitly asks to click a visible control, perform that click and stop if it fails or is unverified; do not substitute a keyboard shortcut, type, or paste content unless the user explicitly authorizes that alternative. Never paste unrelated content as a fallback. "
        "Type into named accessible fields or an OS-confirmed focused rich-text editor; drag, use hotkeys and scroll, take screenshots, and read the current desktop as structured text and controls. "
        "For any failed or unverified action in an approved desktop app, JERVIS queues read-only native diagnostics on one bounded background worker and immediately returns to the conversation; the report appears in the activity panel when ready. Use action='debug_status' with optional job_id to retrieve the latest report. Input is never blindly repeated. action='diagnose' runs the full app/window/control diagnostic synchronously; "
        "the diagnostics tool also provides full system and browser reports. "
        "and CLOSE an application. Prefer screen_click with a control description "
        "over guessed x/y coordinates. Supply target_app when the target window "
        "needs to be brought forward. "
        "Use action='wait_for' with a visible control description and timeout after navigation or loading; it waits without clicking, then inspect the screen before the next action. Never repeat a click solely because a screen update is slow. Use action='close_app' with 'app_name' whenever the user asks to "
        "close, quit or exit a program - 'close Spotify', 'quit Chrome', "
        "'Ferme Steam', 'Schließ Word', 'Discord'u kapat' - in any language. "
        "Closing a program is ALWAYS this tool, even when a plugin deals with "
        "that program (a game updater for Steam, a music plugin for Spotify): "
        "those plugins do their own jobs, they do not close the program. "
        "Always name the application in 'app_name'; there is no action that "
        "closes 'whatever is in front', because that is usually the assistant. "
        "To OPEN an application use the open_app tool instead. "
        "Read the status the tool returns: 'done' means it was confirmed, "
        "'unverified' means it was requested and could NOT be confirmed - say "
        "so rather than claiming success - and 'ask' means nothing was done "
        "and the question must go to the user first."
    ),
    # Used in place of `description` only when a small model is on a tool
    # budget - Gemini still gets the full text. See providers/schema.py.
    "brief": (
        "Controls the computer after app-scoped or session-wide approval. If the user explicitly requests full desktop control, first call grant_full_control; after approval do not ask for per-app access again during this JERVIS session. Failed-action diagnostics run in the background; supports mouse, keyboard, screen reading, and named app control. Sensitive actions still require confirmation; never repeat unverified input."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "mode": {
                "type": "STRING",
                "description": "For screen_watch: start | stop | status (default status)."
            },
            "action": {
                "type": "STRING",
                "description": "grant_full_control (request one session-wide desktop-access approval) | revoke_full_control (revoke all session desktop approvals) | full_control_status | screen_watch (mode=start|stop|status controls continuous local screen awareness; no screenshots are uploaded or saved) | debug_status (optional job_id retrieves background diagnostic results) | type | smart_type | screen_type | click | mouse_click | double_click | right_click | hotkey | press | scroll | move | mouse_move | drag | mouse_drag | copy | paste | screenshot | screen_read | diagnose | wait | wait_for | clear_field | focus_window | close_app | screen_find | screen_click | screen_double_click | screen_right_click | random_data | user_data. For click/double_click/right_click, provide either description (a visible named control) or both x and y coordinates. screen_click/screen_double_click/screen_right_click are explicit named-control variants. screen_type types into one named accessible edit field without clearing it by default; set clear_first=true only when replacement is intended. wait_for waits for a named accessible control to appear without sending input. diagnose reports foreground app, screen-reader health, accessible controls, visible app errors, input availability and visible windows through native Windows inspection. screen_read returns visible text, control roles, bounds, foreground app and open windows. move/mouse_move physically moves the visible Windows cursor; drag physically holds and moves the mouse."
            },
            "app_name": {
                "type": "STRING",
                "description": (
                    "For close_app, or for focus_window to focus an existing application by name (e.g. Chrome): the application to target, named as the "
                    "user said it. Any application running on the machine "
                    "works - there is no fixed list. Never leave this empty."
                )
            },
            "text": {
                "type": "STRING",
                "description": "Text to type or paste"
            },
            "x": {
                "type": "INTEGER",
                "description": "X coordinate (optional; omit for relative movement from the current cursor position)"
            },
            "y": {
                "type": "INTEGER",
                "description": "Y coordinate (optional; omit for relative movement from the current cursor position)"
            },
            "x1": {
                "type": "INTEGER",
                "description": "Drag start X coordinate"
            },
            "y1": {
                "type": "INTEGER",
                "description": "Drag start Y coordinate"
            },
            "x2": {
                "type": "INTEGER",
                "description": "Drag end X coordinate"
            },
            "y2": {
                "type": "INTEGER",
                "description": "Drag end Y coordinate"
            },
            "duration": {
                "type": "NUMBER",
                "description": "Drag duration in seconds (default 0.5; capped at 3)"
            },
            "presses": {
                "type": "INTEGER",
                "description": "Number of key presses (1-50, default 1)"
            },
            "keys": {
                "type": "STRING",
                "description": "Key combination e.g. 'ctrl+c'"
            },
            "key": {
                "type": "STRING",
                "description": "Single key e.g. 'enter'"
            },
            "direction": {
                "type": "STRING",
                "description": "up | down | left | right (for relative mouse movement, also up_down, down_up, left_right or right_left)"
            },
            "amount": {
                "type": "INTEGER",
                "description": "Scroll amount (default: 3)"
            },
            "distance": {
                "type": "INTEGER",
                "description": "Relative mouse travel in pixels (8-600, default 100); used when move has no x/y coordinates"
            },
            "seconds": {
                "type": "NUMBER",
                "description": "Seconds to wait"
            },
            "title": {
                "type": "STRING",
                "description": "Optional exact window title for focus_window; not required when app_name or target_app identifies the application."
            },
            "description": {
                "type": "STRING",
                "description": (
                    "Name or visible label of the control to find/click, such as "
                    "'New Post', 'Search', or 'Send'. screen_click uses accessibility "
                    "and refuses ambiguous or unclickable targets."
                )
            },
            "target": {
                "type": "STRING",
                "description": "Alias for description: the visible name of the control to find or click."
            },
            "app": {
                "type": "STRING",
                "description": "Alias for target_app: the application explicitly named by the user, such as Chrome."
            },
            "timeout": {
                "type": "NUMBER",
                "description": "For wait_for: maximum seconds to wait for a named accessible control (0.5-30, default 8)."
            },
            "max_elements": {
                "type": "INTEGER",
                "description": "Maximum screen controls to return for screen_read (20-300, default 180)"
            },
            "job_id": {
                "type": "STRING",
                "description": "For debug_status: optional background diagnostic job ID; omit for the latest job."
            },
            "target_app": {
                "type": "STRING",
                "description": (
                    "Optional app to bring forward first, such as Chrome, Firefox, "
                    "or Notepad. Use when JARVIS itself has focus or the target app "
                    "is behind another window."
                )
            },
            "type": {
                "type": "STRING",
                "description": "Data type for random_data"
            },
            "field": {
                "type": "STRING",
                "description": "Field for user_data: name|email|city"
            },
            "clear_first": {
                "type": "BOOLEAN",
                "description": "For smart_type, clear the identified field before typing (default true); for screen_type, default false unless explicitly requested."
            },
            "path": {
                "type": "STRING",
                "description": "Save path for screenshot"
            }
        },
        "required": [
            "action"
        ]
    },
    "handler": computer_control,
}
