"""
Accessibility-first screen agent.

This module connects Mark-LVIII's existing screenview and screenact primitives
to the actual computer_control tool. It prefers OS accessibility data and only
uses Gemini vision when the active surface does not expose usable controls.
No local AI models or new third-party packages are required.
"""
from __future__ import annotations

import io
import re
import time
from typing import Optional

from core import outcome, screenact, screenview
from core.appidentity import fold


def _window_rect(handle, pid: int) -> tuple[int, int, int, int]:
    """Return the foreground window rectangle in mouse coordinates."""
    try:
        if screenview._OS == "windows" and handle:
            import ctypes
            from ctypes import wintypes

            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long),
                ]

            rect = RECT()
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(RECT))
            user32.GetWindowRect.restype = ctypes.c_bool
            if user32.GetWindowRect(wintypes.HWND(int(handle)), ctypes.byref(rect)):
                return (int(rect.left), int(rect.top),
                        int(rect.right - rect.left), int(rect.bottom - rect.top))
        elif screenview._OS == "mac" and pid:
            import Quartz

            options = (Quartz.kCGWindowListOptionOnScreenOnly
                       | Quartz.kCGWindowListExcludeDesktopElements)
            rows = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID)
            for row in rows or []:
                if int(row.get("kCGWindowOwnerPID") or 0) != int(pid):
                    continue
                bounds = row.get("kCGWindowBounds") or {}
                return (
                    int(bounds.get("X", 0)), int(bounds.get("Y", 0)),
                    int(bounds.get("Width", 0)), int(bounds.get("Height", 0)),
                )
        elif screenview._OS == "linux" and handle is not None:
            import pyatspi

            ext = handle.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
            return (int(ext.x), int(ext.y), int(ext.width), int(ext.height))
    except Exception:
        pass
    return (0, 0, 0, 0)


def look(timeout_s: float = screenview.SCAN_BUDGET_S) -> screenview.View:
    """Read the foreground window using accessibility first, with OCR last."""
    started = time.monotonic()
    timeout_s = max(0.1, min(float(timeout_s), 5.0))
    deadline = started + timeout_s

    try:
        screenview.ensure_per_monitor_dpi()
        app, title, pid, handle = screenview._foreground()
        windows = screenview.all_windows()
        bounds_dict = screenview.virtual_rect()
        bounds = (
            int(bounds_dict.get("left", 0)), int(bounds_dict.get("top", 0)),
            int(bounds_dict.get("width", 0)), int(bounds_dict.get("height", 0)),
        )
        window_rect = _window_rect(handle, pid)
    except Exception as exc:
        app, title, pid, handle = "", "", 0, None
        windows, bounds, window_rect = [], (0, 0, 0, 0), (0, 0, 0, 0)
        initial_error = f"Could not inspect the desktop: {type(exc).__name__}: {exc}"
    else:
        initial_error = ""

    elements = []
    source = "none"
    degraded = True
    reason = initial_error

    if handle is not None:
        try:
            if screenview._OS == "windows":
                if not screenview._HAS_PYWINAUTO:
                    raise RuntimeError("Windows accessibility needs pywinauto.")
                elements = screenview._scan_windows(
                    handle, screenview.scale_factor(), deadline
                )
                source = "uia"
            elif screenview._OS == "mac":
                if not screenview._HAS_PYOBJC:
                    raise RuntimeError(
                        "macOS accessibility needs pyobjc-framework-ApplicationServices."
                    )
                elements, scanned_title = screenview._scan_mac(pid, deadline)
                title = scanned_title or title
                source = "ax"
            else:
                if not screenview._HAS_ATSPI:
                    raise RuntimeError("Linux accessibility needs pyatspi.")
                elements = screenview._scan_linux(handle, deadline)
                source = "atspi"
            degraded = False
            reason = ""
        except screenview.PartialScan as exc:
            elements = list(exc.elements or [])
            title = getattr(exc, "title", "") or title
            source = { "windows": "uia", "mac": "ax", "linux": "atspi" }.get(
                screenview._OS, "none"
            )
            degraded = True
            reason = "The accessibility scan reached its time limit; only the first visible controls were read."
        except Exception as exc:
            reason = f"Accessibility scan unavailable: {type(exc).__name__}: {exc}"
    elif not reason:
        reason = "There is no identifiable foreground application window."

    interactable = sum(1 for el in elements if el.interactable)
    thin = (
        interactable < screenview.THIN_INTERACTABLE
        and window_rect[2] >= screenview.THIN_MIN_WIDTH
        and window_rect[3] >= screenview.THIN_MIN_HEIGHT
    )
    if (not elements or thin) and screenview._HAS_OCR and time.monotonic() < deadline:
        try:
            monitor_view = type("_MonitorView", (), {"window_rect": window_rect})()
            ocr_elements = screenview._scan_ocr(
                screenview.monitor_rect(monitor_view), deadline
            )
            if ocr_elements:
                elements = ocr_elements
                source = "ocr"
                degraded = True
                reason = "Only OCR text was available; it cannot reliably distinguish buttons from labels."
        except Exception as exc:
            if not reason:
                reason = f"OCR fallback unavailable: {type(exc).__name__}: {exc}"

    digest = screenview._digest_elements(app, title, elements)
    stable_digest = screenview._digest_stable(app, title, elements)
    if not digest:
        digest = screenview._digest_pixels()

    return screenview.View(
        os_name=screenview._OS,
        source=source,
        degraded=degraded,
        reason=reason,
        app=app,
        title=title,
        pid=int(pid or 0),
        bounds=bounds,
        window_rect=window_rect,
        elements=elements,
        windows=windows,
        digest=digest,
        stable_digest=stable_digest,
        scan_ms=(time.monotonic() - started) * 1000.0,
    )


def find_element(
    description: str,
    view: Optional[screenview.View] = None,
    roles=(),
) -> tuple[Optional[screenview.Element], str, screenview.View]:
    """Find one unique interactable element; never choose between duplicates."""
    current = view or look()
    query = fold(str(description or "").strip())
    if not query:
        return None, "No element description was provided.", current

    hits = current.find(
        description,
        roles=roles,
        interactable_only=True,
        limit=20,
    )
    if not hits:
        return None, "No matching accessible control was found.", current

    exact = [el for el in hits if fold(el.label) == query]
    if len(exact) == 1:
        return exact[0], "", current
    if len(exact) > 1:
        names = ", ".join(repr(el.label[:50]) for el in exact[:5])
        return None, f"Several controls exactly match {description!r}: {names}. Ask which one.", current

    # Voice planners often add generic UI nouns that are not part of the
    # accessible name: "Title field", "Search input", "Post title textbox".
    # Strip only those generic suffix terms, then match the remaining phrase
    # against the real control name. Role filtering (for screen_type) and the
    # unique-hit rule still apply, so this cannot select between two Title
    # fields or turn a short vague word into an arbitrary button.
    generic_ui_terms = {
        "field", "input", "textbox", "text box", "entry", "editor",
        "control", "box",
    }
    query_words = [
        fold(token) for token in re.findall(r"\w+", str(description or ""))
    ]
    generic_folded = {fold(term) for term in generic_ui_terms}
    core_words = [
        token for token in query_words if token and token not in generic_folded
    ]
    query_core = "".join(core_words)
    if query_core and query_core != query:
        core_hits = []
        for el in hits:
            label = fold(el.label)
            if not label:
                continue
            # fold() intentionally removes spaces and punctuation, so compare
            # the compact phrase and accept a final control name only at a
            # token boundary after generic UI words have been removed.
            if query_core == label or any(
                "".join(core_words[index:]) == label
                for index in range(len(core_words))
            ):
                core_hits.append(el)
        if len(core_hits) == 1:
            return core_hits[0], "", current
        if len(core_hits) > 1:
            names = ", ".join(
                f"{el.role} {el.label!r}" for el in core_hits[:5]
            )
            return None, (
                f"Several controls could match {description!r}: {names}. "
                "Ask which one."
            ), current

    # Accept a strong substring or a plausible truncated label, but never
    # treat any single fuzzy hit as proof. A short label such as "New" must
    # not be selected for the request "New Post" merely because it is the
    # only result returned by the accessibility tree.
    related = []
    for el in hits:
        label = fold(el.label)
        if not label:
            continue
        if query in label:
            related.append(el)
        elif query.startswith(label) and len(label) >= 5 and (
            len(label) / max(1, len(query)) >= 0.60
        ):
            related.append(el)

    if len(related) == 1:
        return related[0], "", current
    if len(related) > 1:
        names = ", ".join(
            f"{el.role} {el.label!r}" for el in related[:5]
        )
        return None, f"Several controls could match {description!r}: {names}. Ask which one.", current

    names = ", ".join(
        f"{el.role} {el.label!r}" for el in hits[:5]
    )
    detail = f" Similar controls were found: {names}." if names else ""
    return None, (
        f"No control matched {description!r} closely enough to act safely."
        f"{detail} Try the exact visible label."
    ), current


def _vision_point(description: str, view: screenview.View) -> Optional[screenact.Point]:
    """Fallback for canvas/remote surfaces that expose no useful accessibility tree."""
    try:
        from google.genai import types as gtypes
        from core import gemini

        monitor = screenview.monitor_rect(view)
        image, monitor, pixels_per_unit = screenview.capture(monitor)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        prompt = (
            f"This screenshot is {image.width} by {image.height} pixels. "
            f"Locate the visible interface control described as {description!r}. "
            "Return only the center pixel coordinates relative to THIS image, "
            "in the exact format x,y. If it is not clearly visible, return NOT_FOUND. "
            "Do not guess outside the screenshot."
        )
        response = gemini.call(
            [
                gtypes.Part.from_bytes(data=buffer.getvalue(), mime_type="image/png"),
                prompt,
            ],
            tier=gemini.FAST,
            timeout_ms=20_000,
        )
        if response is None:
            return None
        text = (response.text or "").strip()
        if "NOT_FOUND" in text.upper():
            return None
        match = re.search(r"(-?\d+)\s*,\s*(-?\d+)", text)
        if not match:
            return None
        px, py = int(match.group(1)), int(match.group(2))
        if not (0 <= px < image.width and 0 <= py < image.height):
            return None
        x = int(round(monitor["left"] + px / pixels_per_unit))
        y = int(round(monitor["top"] + py / pixels_per_unit))
        return screenact.Point(x, y, origin="vision", label=description)
    except Exception as exc:
        print(f"[ScreenAgent] Vision fallback failed: {type(exc).__name__}: {exc}")
        return None


def find_target(
    description: str,
    *,
    view: Optional[screenview.View] = None,
    allow_vision: bool = True,
    roles=(),
):
    """Return (target, view, source, error). Accessibility always gets first chance."""
    current = view or look()
    element, error, current = find_element(description, current, roles=roles)
    if element is not None:
        return element, current, "accessibility", ""
    if error and "Several controls" in error:
        # Chrome can expose the same human-facing name for more than one
        # control (for example a tab-strip affordance and a page-level item).
        # "New tab" is a low-risk, visually distinctive browser command: use
        # the live screenshot to identify Chrome's plus button in the tab
        # strip instead of asking the user to choose an arbitrary duplicate.
        # If vision cannot identify it confidently, retain the safe refusal.
        app_identity = fold(str(current.app or "").rsplit(".", 1)[0])
        title_identity = fold(str(current.title or ""))
        query = fold(str(description or "").strip())
        chrome_new_tab = (
            ("chrome" in app_identity or "google chrome" in title_identity)
            and query in {
                "newtab", "newtabbutton", "opennewtab",
                "openanewtab", "newtabplusbutton",
            }
        )
        if allow_vision and chrome_new_tab:
            point = _vision_point(
                "the small plus (+) New tab button in Chrome's top tab strip, "
                "beside the open tabs; not a button or link inside the web page",
                current,
            )
            if point is not None:
                return point, current, "vision", ""
        return None, current, "", error
    if allow_vision:
        point = _vision_point(description, current)
        if point is not None:
            return point, current, "vision", ""
    reason = error or current.reason or "The control could not be located."
    return None, current, "", reason


def screen_find(description: str) -> str:
    target, view, source, error = find_target(description)
    if target is None:
        if "Several controls" in error:
            return outcome.ask("screen_find", error, app=view.app)
        return outcome.failed("screen_find", error, app=view.app)
    if isinstance(target, screenview.Element):
        x, y = target.center
        return outcome.done(
            "screen_find", target=target.label, role=target.role,
            x=x, y=y, source=source, app=view.app, verified=True,
        )
    return outcome.unverified(
        "screen_find",
        "the location was estimated from the screenshot, not confirmed by the operating system. Check it before acting.",
        target=description, x=target.x, y=target.y, source=source, app=view.app,
    )


def _foreground_matches(view: screenview.View) -> tuple[bool, str]:
    """Refuse stale targets if focus changed after the screen was inspected."""
    try:
        app, title, pid, _handle = screenview._foreground()
        current_pid = int(pid or 0)
    except Exception as exc:
        return False, f"Could not verify the foreground application ({type(exc).__name__}: {exc})."
    if not current_pid:
        return False, "The foreground application could not be identified; no input was sent."
    if view.pid and current_pid != int(view.pid):
        return False, (
            f"Focus changed from {view.app or 'the inspected application'} "
            f"to {app or title or 'another application'} while locating the control. "
            "No input was sent; inspect the screen again."
        )
    return True, ""


def screen_click(description: str) -> str:
    target, view, source, error = find_target(description)
    if target is None:
        if "Several controls" in error:
            return outcome.ask("screen_click", error, app=view.app)
        return outcome.failed("screen_click", error, app=view.app)

    # The user may switch windows while accessibility/vision is locating
    # the target. Never deliver a stale rectangle into a different app.
    same_app, focus_error = _foreground_matches(view)
    if not same_app:
        return outcome.failed("screen_click", focus_error, app=view.app)

    # Show the dedicated JARVIS pointer marker before input is delivered.
    try:
        from core.pointer_feedback import notify as _pointer_notify
        if isinstance(target, screenview.Element):
            _x, _y = target.center
            _pointer_notify("target", x=_x, y=_y, width=target.rect[2], height=target.rect[3], label=target.label)
        else:
            _pointer_notify("target", x=target.x, y=target.y, label=description)
    except Exception:
        pass

    result = screenact.click(target)
    if not result.ok:
        return outcome.failed(
            "screen_click", result.error or str(result),
            target=description, source=source, app=view.app,
        )

    try:
        from core.pointer_feedback import notify as _pointer_notify
        _px, _py = target.center if isinstance(target, screenview.Element) else (target.x, target.y)
        _pointer_notify("click", x=_px, y=_py, label=description)
    except Exception:
        pass

    after = look()
    if screenview.changed(view, after):
        return outcome.done(
            "screen_click", target=description, source=source,
            app=view.app, input_delivered=True, screen_changed=True,
        )
    return outcome.unverified(
        "screen_click",
        "the click input was delivered, but no visible screen change was detected. Check the target before retrying.",
        target=description, source=source, app=view.app,
        input_delivered=True, screen_changed=False,
    )


def screen_type(
    description: str,
    text: str,
    clear_first: bool = False,
    target_app: str = "",
) -> str:
    """Type into one named OS-identified edit field; never guess a coordinate or password field."""
    target_app = str(target_app or "").strip()
    if target_app:
        focused = screenact.focus_app(target_app)
        if not focused.ok:
            return outcome.failed(
                "screen_type",
                f"Could not bring {target_app!r} to the foreground: {focused.error}",
                app=target_app,
            )
        time.sleep(0.18)

    current = look()
    target, view, source, error = find_target(
        description,
        view=current,
        allow_vision=False,
        roles=(screenview.ROLE_EDIT, screenview.ROLE_COMBOBOX),
    )
    focused_document = False
    if target is None:
        # Rich-text editors (for example, browser-based post composers) are
        # often exposed as a focused UIA Document/Text surface, not an Edit.
        # Permit typing only when the OS explicitly reports that exact named
        # surface as focused. Never click a static text label or guess a point.
        query = fold(str(description or "").strip())
        focused_text = [
            element for element in current.elements
            if element.role == screenview.ROLE_TEXT
            and element.focused and element.enabled and not element.protected
        ]
        exact = [element for element in focused_text if fold(element.label) == query]
        if len(exact) == 1:
            target, focused_document = exact[0], True
            view = current
        elif len(exact) > 1:
            return outcome.ask(
                "screen_type",
                f"Several focused text surfaces exactly match {description!r}. Specify the intended editor.",
                app=current.app,
            )
        else:
            if "Several controls" in error:
                return outcome.ask("screen_type", error, app=view.app)
            reason = error or "No accessible text field or focused document matched."
            return outcome.failed(
                "screen_type",
                f"{reason} Focus the intended editor first; no text was sent.",
                app=view.app,
            )

    same_app, focus_error = _foreground_matches(view)
    if not same_app:
        return outcome.failed("screen_type", focus_error, app=view.app)

    if focused_document:
        if clear_first:
            return outcome.failed(
                "screen_type",
                "Replacing all content in a rich-text document is not supported by this action. No text was sent; use an explicit selection/editing step first.",
                target=target.label, app=view.app,
            )
        # Do not click a focused rich-text document: that would move the caret.
        # Insert at the OS-reported caret; never clear the whole document here.
        result = screenact.type_text(text, target=None, clear_first=False)
    else:
        result = screenact.type_text(
            text, target=target, clear_first=bool(clear_first)
        )
    if not result.ok:
        return outcome.failed(
            "screen_type", result.error or str(result),
            target=target.label, app=view.app,
        )

    try:
        from core.pointer_feedback import notify as _pointer_notify
        _fx, _fy = target.center
        _pointer_notify("target", x=_fx, y=_fy, width=target.rect[2], height=target.rect[3], label=target.label)
    except Exception:
        pass

    actual = screenact.field_text()
    if actual is not None and screenact.text_landed(text, actual):
        return outcome.done(
            "screen_type", target=target.label, app=view.app,
            typed=True, verified=True,
        )
    return outcome.unverified(
        "screen_type",
        "the text input was sent, but the field contents could not be verified. Check the field before retrying.",
        target=target.label, app=view.app, typed=True,
    )