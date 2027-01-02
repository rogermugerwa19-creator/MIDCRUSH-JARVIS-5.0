
from __future__ import annotations

import asyncio
import concurrent.futures
import os
import re
import platform
import shutil
import subprocess
import threading
import time
import webbrowser
from urllib.parse import quote_plus, urlsplit
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from core import appidentity, outcome

# Importing playwright cost 198 ms at every launch, paid by action discovery
# whether or not a browser was ever opened. It is the second-largest import in
# the project after pyautogui, and together the two were 78% of all module
# import time on the boot path.
#
# Playwright is optional. The user's existing browser can be controlled
# through the Windows desktop mouse, keyboard and accessibility tree without
# Playwright. Only an explicitly JERVIS-owned automation session needs it;
# _load_playwright() raises a precise installation error if that path is used.

# Annotations only — `from __future__ import annotations` above makes every one
# of them a string, so these names are never looked up at runtime and cost
# nothing outside a type checker.
if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, Page, Playwright

# WHY THIS FILE DOES NOT USE core/lazyimport.py's LazyModule LIKE THE OTHERS
#     Every other deferral in this project stands a proxy in for a whole module,
#     because the call sites say `pyautogui.press(...)` and a proxy answers that
#     the same way the module would. What this file needs are two SYMBOLS out of
#     a module: a factory function, and an exception class used in `except`.
#
#     `except` will not take a proxy. It requires a real class inheriting from
#     BaseException, checked by the interpreter at the moment the exception is
#     raised, and a LazyModule there raises TypeError instead of catching
#     anything — the original error then disappears underneath a complaint about
#     the except clause. So these two are bound as real globals instead.
#
# PlaywrightTimeout starts as a private class that is never raised, so an
# `except PlaywrightTimeout:` somehow reached before a session exists catches
# nothing rather than failing that same way.
class _PlaywrightNotLoaded(Exception):
    """Placeholder exception — declared so `except` clauses stay valid, and
    deliberately never raised anywhere."""


async_playwright = None
PlaywrightTimeout: type[BaseException] = _PlaywrightNotLoaded


def _load_playwright() -> None:
    """Import playwright and bind the two runtime symbols. Idempotent."""
    global async_playwright, PlaywrightTimeout
    if async_playwright is not None:
        return
    from playwright.async_api import (          # noqa: PLC0415 — deliberate
        async_playwright as _ap,
        TimeoutError as _timeout,
    )
    async_playwright = _ap
    PlaywrightTimeout = _timeout


_OS = platform.system()   # "Windows" | "Darwin" | "Linux"

# Common site names are destinations, not search terms. Keep this deliberately
# small and explicit: guessing arbitrary brand domains can send users to the
# wrong site. Extend only with well-known canonical home pages.
_SITE_URLS = {
    "blogger": "https://www.blogger.com/",
    "youtube": "https://www.youtube.com/",
    "gmail": "https://mail.google.com/",
    "google drive": "https://drive.google.com/",
    "google docs": "https://docs.google.com/",
    "google sheets": "https://sheets.google.com/",
    "google": "https://www.google.com/",
    "facebook": "https://www.facebook.com/",
    "instagram": "https://www.instagram.com/",
    "tiktok": "https://www.tiktok.com/",
    "whatsapp": "https://web.whatsapp.com/",
    "telegram": "https://web.telegram.org/",
    "github": "https://github.com/",
    "canva": "https://www.canva.com/",
    "netflix": "https://www.netflix.com/",
}

def _site_url_from_intent(value: str) -> str:
    """Resolve explicit 'open/search for <brand> website' requests to its home URL."""
    text = " ".join(str(value or "").lower().strip().split())
    if not text:
        return ""
    # Strip common navigation wording, but retain the site name itself.
    text = re.sub(r"^(?:please\s+)?(?:open|visit|go\s+to|navigate\s+to|search\s+for|find)\s+", "", text)
    text = re.sub(r"^(?:the|a)\s+", "", text)
    text = re.sub(r"\s+(?:in|on|using)\s+(?:google\s+)?(?:chrome|edge|firefox|opera|brave|vivaldi)$", "", text)
    text = re.sub(r"\s+(?:website|web\s*site|site|homepage|home\s*page)$", "", text)
    text = text.strip(" .,!?'" + chr(34))
    return _SITE_URLS.get(text, "")

def _normalize_url(url: str) -> str:
    """
    Canonical site names (including 'Blogger website') resolve to known home URLs.
    Domains and full URLs pass through; unknown bare words default to .com.
    """
    url = url.strip()
    direct = _site_url_from_intent(url)
    if direct:
        return direct
    # Trailing sentence punctuation is never part of an address, and it arrives
    # more often than anyone would guess: a name lifted out of a sentence brings
    # the full stop with it, and youtube.com/@name./videos opens an error page
    # that looks like a page. Stripping it costs nothing and is true of every
    # site in every language.
    url = url.rstrip(".,;:!?'\"")
    if not url:
        return "about:blank"
    if "://" in url:
        return url
    # No dot at all → assume .com  (e.g. "instagram" → "instagram.com")
    if "." not in url:
        url = url + ".com"
    return "https://" + url


def _user_agent() -> str:
    if _OS == "Windows":
        return (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    if _OS == "Darwin":
        return (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    return (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )


def _real_profile_dir(browser: str) -> str:
    home  = Path.home()
    local = os.environ.get("LOCALAPPDATA", "")
    roam  = os.environ.get("APPDATA", "")

    candidates: list[Path] = []

    if _OS == "Windows":
        m = {
            "chrome":   [Path(local) / "Google"          / "Chrome"          / "User Data"],
            "edge":     [Path(local) / "Microsoft"        / "Edge"            / "User Data"],
            "brave":    [Path(local) / "BraveSoftware"    / "Brave-Browser"   / "User Data"],
            "vivaldi":  [Path(local) / "Vivaldi"          / "User Data"],
            "opera":    [Path(roam)  / "Opera Software"   / "Opera Stable",
                         Path(local) / "Opera Software"   / "Opera Stable"],
            "operagx":  [Path(roam)  / "Opera Software"   / "Opera GX Stable",
                         Path(local) / "Opera Software"   / "Opera GX Stable"],
        }
        candidates = m.get(browser, [])

    elif _OS == "Darwin":
        lib = home / "Library" / "Application Support"
        m = {
            "chrome":   [lib / "Google"             / "Chrome"],
            "edge":     [lib / "Microsoft Edge"],
            "brave":    [lib / "BraveSoftware"       / "Brave-Browser"],
            "vivaldi":  [lib / "Vivaldi"],
            "opera":    [lib / "com.operasoftware.Opera"],
            "operagx":  [lib / "com.operasoftware.OperaGX"],
        }
        candidates = m.get(browser, [])

    elif _OS == "Linux":
        cfg = home / ".config"
        m = {
            "chrome":   [cfg / "google-chrome", cfg / "chromium"],
            "edge":     [cfg / "microsoft-edge"],
            "brave":    [cfg / "BraveSoftware" / "Brave-Browser"],
            "vivaldi":  [cfg / "vivaldi"],
            "opera":    [cfg / "opera"],
            "operagx":  [cfg / "opera-gx"],
        }
        candidates = m.get(browser, [])

    for p in candidates:
        if p.exists():
            print(f"[Browser] ✅ Real profile found for {browser}: {p}")
            return str(p)

    fallback = home / ".jarvis_profiles" / browser
    fallback.mkdir(parents=True, exist_ok=True)
    print(f"[Browser] ⚠️  Real profile not found for {browser}, using: {fallback}")
    return str(fallback)

def _firefox_profile_dir() -> Optional[str]:
    home = Path.home()

    if _OS == "Windows":
        base = Path(os.environ.get("APPDATA", "")) / "Mozilla" / "Firefox"
    elif _OS == "Darwin":
        base = home / "Library" / "Application Support" / "Firefox"
    else:
        base = home / ".mozilla" / "firefox"

    ini = base / "profiles.ini"
    if not ini.exists():
        return None

    current: dict[str, str] = {}
    default_path: Optional[str] = None

    for line in ini.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line.startswith("["):
            p = current.get("Path", "")
            if p and current.get("Default") == "1":
                is_rel = current.get("IsRelative", "1") == "1"
                default_path = str(base / p) if is_rel else p
            current = {}
        elif "=" in line:
            k, _, v = line.partition("=")
            current[k.strip()] = v.strip()

    p = current.get("Path", "")
    if p and current.get("Default") == "1":
        is_rel = current.get("IsRelative", "1") == "1"
        default_path = str(base / p) if is_rel else p

    if default_path and Path(default_path).exists():
        print(f"[Browser] Firefox real profile: {default_path}")
        return default_path
    return None

def _find_opera_windows() -> Optional[str]:
    local  = os.environ.get("LOCALAPPDATA", "")
    prog   = os.environ.get("PROGRAMFILES", "")
    prog86 = os.environ.get("PROGRAMFILES(X86)", "")

    candidates = [
        Path(local)  / "Programs" / "Opera"    / "opera.exe",
        Path(local)  / "Programs" / "Opera GX" / "opera.exe",
        Path(prog)   / "Opera"    / "opera.exe",
        Path(prog86) / "Opera"    / "opera.exe",
    ]
    for p in candidates:
        if p.exists():
            print(f"[Browser] Opera found at: {p}")
            return str(p)

    try:
        import winreg
        keys = [
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\opera.exe",
            r"SOFTWARE\Clients\StartMenuInternet\OperaStable\shell\open\command",
            r"SOFTWARE\Clients\StartMenuInternet\OperaGXStable\shell\open\command",
            r"SOFTWARE\Clients\StartMenuInternet\opera\shell\open\command",
        ]
        for key_path in keys:
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    k   = winreg.OpenKey(hive, key_path)
                    val = winreg.QueryValue(k, None)
                    winreg.CloseKey(k)
                    exe = val.strip().strip('"').split('"')[0].split(" --")[0].strip()
                    if exe and Path(exe).exists():
                        print(f"[Browser] Opera found via registry: {exe}")
                        return exe
                except Exception:
                    continue
    except Exception:
        pass

    return shutil.which("opera") or None

def _find_exe_windows(prog_name: str) -> Optional[str]:
    try:
        import winreg
        paths_to_try = [
            rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{prog_name}.exe",
            rf"SOFTWARE\Clients\StartMenuInternet\{prog_name}\shell\open\command",
        ]
        for key_path in paths_to_try:
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    k   = winreg.OpenKey(hive, key_path)
                    val = winreg.QueryValue(k, None)
                    winreg.CloseKey(k)
                    exe = val.strip().strip('"').split('"')[0].split(" --")[0].strip()
                    if exe and Path(exe).exists():
                        return exe
                except Exception:
                    continue
    except Exception:
        pass
    return None

_BROWSER_SPECS: dict[str, dict] = {
    "Windows": {
        "chrome":   {"engine": "chromium", "channel": "chrome",  "bins": []},
        "edge":     {"engine": "chromium", "channel": "msedge",  "bins": []},
        "firefox":  {"engine": "firefox",  "channel": None,      "bins": ["firefox.exe"]},
        "opera":    {"engine": "chromium", "channel": None,      "bins": ["opera.exe"],  "special": "opera_windows"},
        "operagx":  {"engine": "chromium", "channel": None,      "bins": [],             "special": "opera_windows"},
        "brave":    {"engine": "chromium", "channel": None,      "bins": ["brave.exe"]},
        "vivaldi":  {"engine": "chromium", "channel": None,      "bins": ["vivaldi.exe"]},
        "safari":   None,
    },
    "Darwin": {
        "chrome":   {"engine": "chromium", "channel": "chrome",  "bins": []},
        "edge":     {"engine": "chromium", "channel": "msedge",  "bins": ["microsoft-edge"]},
        "firefox":  {"engine": "firefox",  "channel": None,      "bins": ["firefox"]},
        "opera":    {"engine": "chromium", "channel": None,      "bins": ["opera"]},
        "operagx":  {"engine": "chromium", "channel": None,      "bins": ["opera"]},
        "brave":    {"engine": "chromium", "channel": None,      "bins": ["brave browser", "brave"]},
        "vivaldi":  {"engine": "chromium", "channel": None,      "bins": ["vivaldi"]},
        "safari":   {"engine": "webkit",   "channel": None,      "bins": []},
    },
    "Linux": {
        "chrome":   {"engine": "chromium", "channel": None,
                     "bins": ["google-chrome", "google-chrome-stable", "chromium-browser", "chromium"]},
        "edge":     {"engine": "chromium", "channel": None,
                     "bins": ["microsoft-edge", "microsoft-edge-stable"]},
        "firefox":  {"engine": "firefox",  "channel": None, "bins": ["firefox"]},
        "opera":    {"engine": "chromium", "channel": None, "bins": ["opera", "opera-stable"]},
        "operagx":  {"engine": "chromium", "channel": None, "bins": ["opera", "opera-stable"]},
        "brave":    {"engine": "chromium", "channel": None, "bins": ["brave-browser", "brave"]},
        "vivaldi":  {"engine": "chromium", "channel": None, "bins": ["vivaldi-stable", "vivaldi"]},
        "safari":   None,
    },
}

_ALIASES: dict[str, str] = {
    "google chrome":   "chrome",
    "google-chrome":   "chrome",
    "microsoft edge":  "edge",
    "ms edge":         "edge",
    "msedge":          "edge",
    "mozilla firefox": "firefox",
    "opera gx":        "operagx",
    "opera_gx":        "operagx",
}


def _resolve_browser(name: str) -> dict | None:
    name   = _ALIASES.get(name.lower().strip(), name.lower().strip())
    os_map = _BROWSER_SPECS.get(_OS, {})
    spec   = os_map.get(name)
    if spec is None:
        return None

    engine  = spec["engine"]
    channel = spec.get("channel")
    bins    = spec.get("bins", [])
    exe     = None

    if spec.get("special") == "opera_windows":
        exe = _find_opera_windows()
        if not exe:
            print(f"[Browser] ⚠️  Opera executable not found on Windows.")
        return {"engine": engine, "exe": exe, "channel": channel}

    for b in bins:
        found = shutil.which(b)
        if found:
            exe = found
            break

    if not exe and _OS == "Darwin":
        app_names = {
            "chrome":  ["Google Chrome.app"],
            "edge":    ["Microsoft Edge.app"],
            "firefox": ["Firefox.app"],
            "opera":   ["Opera.app", "Opera GX.app"],
            "brave":   ["Brave Browser.app"],
            "vivaldi": ["Vivaldi.app"],
        }
        for app in app_names.get(name, []):
            app_dir = Path("/Applications") / app / "Contents" / "MacOS"
            if app_dir.exists():
                found_bins = list(app_dir.iterdir())
                if found_bins:
                    exe = str(found_bins[0])
                    break

    if not exe and _OS == "Windows" and not channel:
        exe = _find_exe_windows(name)

    return {"engine": engine, "exe": exe, "channel": channel}


def _detect_default_browser() -> str:
    try:
        if _OS == "Windows":
            import winreg
            k = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\Shell\Associations"
                r"\UrlAssociations\http\UserChoice",
            )
            prog_id = winreg.QueryValueEx(k, "ProgId")[0].lower()
            winreg.CloseKey(k)
            for kw in ("edge", "firefox", "opera", "brave", "vivaldi", "chrome"):
                if kw in prog_id:
                    return kw
        elif _OS == "Darwin":
            out = subprocess.run(
                ["defaults", "read",
                 "com.apple.LaunchServices/com.apple.launchservices.secure",
                 "LSHandlers"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
            ).stdout.lower()
            for kw in ("firefox", "opera", "brave", "vivaldi", "safari", "chrome", "edge"):
                if kw in out:
                    return kw
        elif _OS == "Linux":
            out = subprocess.run(
                ["xdg-settings", "get", "default-web-browser"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
            ).stdout.lower()
            for kw in ("firefox", "opera", "brave", "vivaldi", "chrome", "edge"):
                if kw in out:
                    return kw
    except Exception:
        pass
    return "chrome"


def _browser_from_window(process: str, title: str = "") -> str | None:
    """Identify a browser from OS process identity, using title only as fallback."""
    stem = Path(str(process or "")).name.lower()
    aliases = {"chrome.exe": "chrome", "chromium.exe": "chrome", "msedge.exe": "edge", "microsoft-edge.exe": "edge", "firefox.exe": "firefox", "brave.exe": "brave", "opera.exe": "opera", "vivaldi.exe": "vivaldi"}
    if stem in aliases:
        return aliases[stem]
    folded = str(title or "").casefold()
    for suffix, name in ((" - google chrome", "chrome"), (" - microsoft edge", "edge"), (" - mozilla firefox", "firefox"), (" - brave", "brave"), (" - opera", "opera"), (" - vivaldi", "vivaldi")):
        if folded.endswith(suffix):
            return name
    return None


def _detect_foreground_browser() -> str | None:
    """Find the browser actually in front; never substitute the system default."""
    try:
        from core import screenview
        view = screenview.look(budget_s=1.2, allow_ocr=False)
        found = _browser_from_window(view.app, view.title)
        if found:
            return found
        if view.pid and screenview.is_own_pid(int(view.pid)):
            for _pid, process, title in screenview.front_windows(24):
                found = _browser_from_window(process, title)
                if found:
                    return found
    except Exception as exc:
        print(f"[Browser] foreground browser detection failed: {exc}")
    return None


def _browser_diagnostics() -> str:
    """Return a compact, evidence-based report of foreground app/browser state."""
    try:
        from core import screenview
        view = screenview.look(budget_s=2.0, allow_ocr=False)
        browser = _browser_from_window(view.app, view.title)
        if not browser and view.pid and screenview.is_own_pid(int(view.pid)):
            for _pid, process, title in screenview.front_windows(24):
                browser = _browser_from_window(process, title)
                if browser:
                    break
        windows = []
        for process, title in (view.windows or [])[:30]:
            kind = _browser_from_window(process, title)
            windows.append(f"{process}: {title[:100]}" + (f" [{kind}]" if kind else ""))
        return (f"Desktop diagnostics: foreground_process={view.app or 'unknown'}; "
                f"foreground_title={view.title or 'unknown'}; pid={view.pid or 0}; "
                f"screen_source={view.source}; degraded={view.degraded}; "
                f"browser_context={browser or 'not identified'}; "
                f"screen_reason={view.reason or 'none'}; "
                f"visible_windows={'; '.join(windows) if windows else 'none reported'}")
    except Exception as exc:
        return outcome.failed("browser_control", f"desktop diagnostics failed: {type(exc).__name__}: {exc}")


_SEARCH_ENGINES: dict[str, str] = {
    "google":     "https://www.google.com/search?q=",
    "bing":       "https://www.bing.com/search?q=",
    "duckduckgo": "https://duckduckgo.com/?q=",
    "yandex":     "https://yandex.com/search/?text=",
}

_MAC_APP_NAMES: dict[str, str] = {
    "chrome":  "Google Chrome",
    "edge":    "Microsoft Edge",
    "firefox": "Firefox",
    "opera":   "Opera",
    "operagx": "Opera GX",
    "brave":   "Brave Browser",
    "vivaldi": "Vivaldi",
    "safari":  "Safari",
}

# Windows registry lookup names for browsers whose spec has no explicit binary
_WIN_EXE_HINTS: dict[str, str] = {"chrome": "chrome", "edge": "msedge"}


# Chromium builds the accessibility tree for a PAGE only when it believes
# something is listening. Nothing an outside program can do convinces it — both
# a UIA walk and a WM_GETOBJECT probe were tried against a running browser and
# returned the same empty panes.
#
# But the browser we START is ours to configure, and one flag changes the whole
# picture. Measured on Edge, same page, same profile:
#
#     plain                                21 elements, page text: 4
#     --force-renderer-accessibility       25 elements, page text: 7,
#                                          including a clickable link
#
# That is the difference between a page the assistant can read and click by
# name, in the user's OWN signed-in browser, and one it has to guess at from a
# screenshot or drive from a second window where nobody is logged in.
#
# It applies only when this launches the browser. A browser already running
# ignores the flag and simply takes the URL, which is correct: we are not
# restarting somebody's browser to gain a feature.
_CHROMIUM_FAMILY = frozenset({"chrome", "edge", "opera", "operagx", "brave",
                              "vivaldi"})


def _launch_flags(name: str) -> list[str]:
    return (["--force-renderer-accessibility"]
            if name in _CHROMIUM_FAMILY else [])


def _native_outcome(name: str, url: str) -> str:
    """What a native launch actually established, as opposed to what it asked for.

    THIS RETURNED A SENTENCE SAYING "Opened", AND IT WAS NOT TRUE ENOUGH
        Handing a URL to a browser executable proves one thing: the executable
        started. It proves nothing about the page. The address may 404, redirect
        to a sign-in wall, or - the case that exposed this - be an address the
        model invented because it did not know the real one.

        Asked to open a user's own YouTube channel, the model guessed a path
        that does not exist. The browser opened it, this function answered
        "Opened in operagx: <that address>", and the assistant reported the
        channel as open while the screen showed an error page. A bare success
        sentence is exactly the invitation to invent the rest that the rest of
        this project spent a release removing.

    The browser itself CAN be confirmed, cheaply, from the process table, so
    that part is reported as fact and the page is reported as unconfirmed. Two
    different things, said separately, which is the whole point of the outcome
    vocabulary.
    """
    running = bool(appidentity.running(name))
    if not url:
        if running:
            return outcome.done("browser_control", browser=name, opened=True,
                                verified=True)
        return outcome.unverified(
            "browser_control",
            "the browser was launched but has not appeared in the process list "
            "yet", browser=name)
    # Native launch has no Playwright page handle, but Windows can still
    # report the visible browser window and its active-tab title. Use that
    # evidence to confirm common branded destinations (notably Blogger) rather
    # than asking the user to inspect the window manually. Never infer a page
    # load from Popen/process existence alone.
    host = (urlsplit(url).hostname or "").lower()
    host_parts = [part for part in host.split(".") if part and part != "www"]
    site_token = host_parts[-2] if len(host_parts) >= 2 else (host_parts[0] if host_parts else "")
    deadline = time.monotonic() + 3.0
    last_title = ""
    while time.monotonic() < deadline:
        try:
            from core import screenview
            for _pid, process, title in screenview.front_windows(24):
                if _browser_from_window(process, title) != name:
                    continue
                last_title = str(title or "")
                if site_token and site_token.casefold() in last_title.casefold():
                    return outcome.done(
                        "browser_control", browser=name, opened=url,
                        window_title=last_title[:180], verified=True,
                        verification="visible browser window title matches requested site",
                    )
        except Exception as exc:
            print(f"[Browser] Native page visibility check failed: {exc}")
        time.sleep(0.25)
    reason = (
        "the requested browser process exists, but its visible active-tab title "
        "did not confirm the requested site; the page may still be loading, "
        "redirected, or hidden in another tab. Do not claim it is open"
    )
    return outcome.unverified(
        "browser_control", reason,
        browser=name, url=url, browser_running=running,
        visible_window_title=last_title[:180] if last_title else "not observed",
    )


def _open_native(url: str, browser_name: Optional[str]) -> str:
    """
    Opens the user's REAL browser normally — with their own profile,
    logged-in accounts and extensions. No automation attaches, so an
    about:blank tab or a blank profile NEVER shows up.
    If url is empty the browser starts with no URL (its own start page /
    session restore) — exactly as if the user had opened it themselves.
    Works on all three of Windows / macOS / Linux.
    """
    url = _normalize_url(url) if url and url.strip() else ""
    if url == "about:blank":
        url = ""

    name = None
    if browser_name:
        name = _ALIASES.get(browser_name.lower().strip(), browser_name.lower().strip())
    elif not url:
        # No URL → only a window will open; needs the default browser's exe
        name = _detect_default_browser()

    # Specific browser → launch its own executable, exactly like the user would.
    if name:
        if _OS == "Darwin":
            app = _MAC_APP_NAMES.get(name)
            if app:
                cmd = ["open", "-a", app] + ([url] if url else [])
                try:
                    subprocess.run(cmd, check=True, timeout=10)
                    return _native_outcome(name, url)
                except Exception as e:
                    print(f"[Browser] 'open -a {app}' failed ({e}), trying binary…")

        spec = _resolve_browser(name)
        exe  = spec.get("exe") if spec else None
        if not exe and _OS == "Windows":
            if name in ("opera", "operagx"):
                exe = _find_opera_windows()
            else:
                exe = _find_exe_windows(_WIN_EXE_HINTS.get(name, name))
        if exe:
            try:
                subprocess.Popen(
                    [exe] + _launch_flags(name) + ([url] if url else []),
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                return _native_outcome(name, url)
            except Exception as e:
                print(f"[Browser] Native launch failed for {name}: {e}")
        # An explicitly named browser is a hard target, never a preference.
        # Falling through to os.startfile here silently opened Edge when the
        # user had asked for Chrome but Chrome could not be resolved.
        return outcome.failed(
            "browser_control",
            f"the requested browser '{name}' could not be found or launched; "
            "I did not substitute another browser",
            browser=name,
        )

    if not url:
        return outcome.failed(
            "browser_control",
            "no browser was found and no address was given to open")

    # Default browser via the OS — exactly like the user clicking a link.
    try:
        if _OS == "Windows":
            os.startfile(url)                       # ShellExecute → default browser
        elif _OS == "Darwin":
            subprocess.run(["open", url], check=True, timeout=10)
        else:
            subprocess.Popen(
                ["xdg-open", url],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        # HANDED TO THE OPERATING SYSTEM, NOT CONFIRMED.
        #
        # os.startfile / open / xdg-open all return as soon as the request is
        # accepted. None of them waits for a browser, and none reports whether
        # the page loaded — the same gap that made open_app say "Opened
        # Spotify." off the back of a shell starting. Unlike the playwright
        # path above there is no page object here to read a url from, so this
        # says what it actually knows.
        return outcome.unverified(
            "browser_control",
            "the address was handed to the system's default browser, which "
            "does not report back - the page is not confirmed open",
            url=url)
    except Exception:
        try:
            if webbrowser.open(url):
                return outcome.unverified(
                    "browser_control",
                    "the address was handed to the default browser, which does "
                    "not report back - the page is not confirmed open",
                    url=url)
        except Exception:
            pass
        return outcome.failed(
            "browser_control",
            "no browser on this system could be opened", url=url)


async def _unique_actionable(locator):
    """Return (element, state, count), never selecting an arbitrary match."""
    try:
        count = await locator.count()
    except Exception:
        return None, "none", 0
    if count <= 0:
        return None, "none", 0

    matches = []
    for index in range(count):
        element = locator.nth(index)
        try:
            if await element.is_visible() and await element.is_enabled():
                matches.append(element)
                if len(matches) > 1:
                    return None, "ambiguous", len(matches)
        except Exception:
            continue

    if not matches:
        return None, "none", 0
    return matches[0], "one", 1


class _BrowserSession:
    """
    A full session for one browser instance.
    All browsers open on the real profile via launch_persistent_context.
    """

    def __init__(self, browser_name: str):
        self.browser_name = browser_name
        self._spec        = _resolve_browser(browser_name)

        self._loop:    asyncio.AbstractEventLoop | None = None
        self._thread:  threading.Thread | None          = None
        self._ready    = threading.Event()

        self._pw:      Playwright     | None = None
        self._context: BrowserContext | None = None
        self._page:    Page           | None = None
        # "real" when the user's own browser profile was opened, "separate"
        # when their browser was already running and a private automation
        # profile had to be used instead. The difference is every sign-in they
        # have, so it is reported rather than only printed.
        self.profile_kind: str = ""

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run_loop,
            daemon=True,
            name=f"BrowserThread-{self.browser_name}",
        )
        self._thread.start()
        self._ready.wait(timeout=20)

    def _run_loop(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._async_init())
        self._ready.set()
        self._loop.run_forever()

    async def _async_init(self):
        # The one door into a live session: nothing in this class reaches
        # async_playwright or PlaywrightTimeout without coming through here
        # first, so binding them at this point is enough for the whole file.
        _load_playwright()
        self._pw = await async_playwright().start()

    def run(self, coro, timeout: int = 60) -> str:
        if not self._loop:
            raise RuntimeError(f"Session for '{self.browser_name}' not started.")
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        try:
            return future.result(timeout=timeout)
        except TimeoutError:
            # A timed-out Playwright task must not keep typing or clicking
            # after the caller has already reported that the operation ended.
            future.cancel()
            raise

    def close(self):
        if self._loop:
            asyncio.run_coroutine_threadsafe(self._async_close(), self._loop).result(10)

    async def _async_close(self):
        if self._context:
            try:
                await self._context.close()
            except Exception:
                pass
        if self._pw:
            try:
                await self._pw.stop()
            except Exception:
                pass
        self._context = self._page = None

    async def _adopt_page(self) -> Page:
        """
        launch_persistent_context already opens a starting tab.
        Instead of opening a new blank tab (about:blank), it adopts that tab —
        so the user never sees an extra blank tab.
        """
        await asyncio.sleep(0.3)
        pages = self._context.pages
        return pages[0] if pages else await self._context.new_page()

    async def _launch(self):
        """
        Launches the browser with the real user profile.
        Does nothing if the context is already open.
        """
        if self._context is not None:
            return

        if self._spec is None:
            raise RuntimeError(
                f"'{self.browser_name}' bu platformda ({_OS}) desteklenmiyor."
            )

        engine_name = self._spec["engine"]
        exe         = self._spec["exe"]
        channel     = self._spec["channel"]
        engine_obj  = getattr(self._pw, engine_name)

        if engine_name == "firefox":
            profile = _firefox_profile_dir() or str(
                Path.home() / ".jarvis_profiles" / "firefox"
            )
            kwargs: dict = {
                "headless":    False,
                "slow_mo":     0,
                "viewport":    None,
                "no_viewport": True,
                "timeout":     25_000,
            }
            if exe:
                kwargs["executable_path"] = exe
            try:
                self._context = await engine_obj.launch_persistent_context(profile, **kwargs)
            except Exception as e:
                print(f"[Browser] Firefox real profile failed ({e}), using JARVIS profile")
                jarvis = str(Path.home() / ".jarvis_profiles" / "firefox_jarvis")
                Path(jarvis).mkdir(parents=True, exist_ok=True)
                self._context = await engine_obj.launch_persistent_context(jarvis, **kwargs)

            self._page = await self._adopt_page()
            print(f"[Browser] ✅ Firefox launched")
            return

        if engine_name == "webkit":
            safari_profile = str(Path.home() / ".jarvis_profiles" / "safari")
            Path(safari_profile).mkdir(parents=True, exist_ok=True)
            kwargs = {
                "headless":    False,
                "slow_mo":     0,
                "viewport":    None,
                "no_viewport": True,
                "timeout":     25_000,
            }
            self._context = await engine_obj.launch_persistent_context(safari_profile, **kwargs)
            self._page = await self._adopt_page()
            print(f"[Browser] ✅ Safari launched")
            return

        profile = _real_profile_dir(self.browser_name)

        kwargs = {
            "headless":    False,
            "slow_mo":     0,
            "viewport":    None,
            "no_viewport": True,
            "timeout":     25_000,
            "args": [
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--disable-default-apps",
                "--no-default-browser-check",
            ],
        }

        if exe:
            kwargs["executable_path"] = exe
        elif channel:
            kwargs["channel"] = channel

        label = (
            f"{self.browser_name}"
            + (f"/{channel}" if channel else "")
            + (f" @ {exe}" if exe else "")
        )

        # ASK FIRST, INSTEAD OF WAITING 25 SECONDS TO BE TOLD.
        #
        # A Chromium profile can only be open once. If the user already has the
        # browser running — which is the normal state of a browser — then
        # launch_persistent_context on their real profile cannot succeed, and
        # the way it fails is by sitting on the timeout above before raising.
        # Every "open this page" then cost twenty-five seconds of nothing
        # before the fallback even started, and the fallback is a profile with
        # none of their sign-ins in it.
        #
        # Whether the browser is running is a question the process table
        # answers in milliseconds, and core/appidentity was already built to
        # ask it. Knowing up front turns a long silence into an immediate,
        # explainable outcome.
        already = appidentity.running(self.browser_name)
        if already:
            raise RuntimeError(
                f"{self.browser_name} is already running in the user's own profile. "
                "JERVIS will not start a second browser or a blank profile. "
                "Use the native desktop controls to work in the existing window."
            )
        if not already:
            try:
                self._context = await engine_obj.launch_persistent_context(profile, **kwargs)
                self._page = await self._adopt_page()
                self.profile_kind = "real"
                print(f"[Browser] Launched [{label}] with the user's real profile.")
                return
            except Exception as exc:
                raise RuntimeError(
                    f"Could not open the user's real {self.browser_name} profile: {exc}. "
                    "JERVIS refused to create a separate empty profile. "
                    "Open the user's browser normally and use native desktop control."
                ) from exc



    async def _get_page(self) -> Page:
        await self._launch()
        # If somehow page got closed, open a fresh one
        if self._page is None or self._page.is_closed():
            self._page = await self._context.new_page()
            await asyncio.sleep(0.2)
        return self._page

    async def go_to(self, url: str) -> str:

        url      = _normalize_url(url)
        page     = await self._get_page()
        prev_url = page.url

        async def _do_goto(p: Page) -> str:
            """Attempt navigation and return the resulting URL (may still be blank)."""
            try:
                await p.goto(url, wait_until="domcontentloaded", timeout=30_000)
                await asyncio.sleep(0.3)
            except PlaywrightTimeout:
                pass   # page may have partially loaded — check URL below
            except Exception as e:
                print(f"[Browser] goto exception (non-fatal): {e}")
            return p.url

        result_url = await _do_goto(page)

        if result_url in ("about:blank", "", None, prev_url) and prev_url in ("about:blank", "", None):
            print(f"[Browser] Still blank after goto — retrying on new tab: {url}")
            try:
                new_page   = await self._context.new_page()
                self._page = new_page
                result_url = await _do_goto(new_page)
            except Exception as e:
                print(f"[Browser] New-tab retry failed: {e}")

        if result_url and result_url not in ("about:blank", "", None):
            # Verified, and cheaply: this is the page's OWN url read back after
            # navigation, not the one we asked for. A redirect, a login wall or
            # a captive portal all show up here as a different address, which
            # is exactly what the user needs to hear about.
            #
            # The profile is reported for the same reason. When the user's
            # browser was already running its profile is locked, so the page
            # opens in a separate one where they are signed in to nothing —
            # and a Gmail that asks them to log in looks like a broken
            # assistant unless somebody says why.
            if self.profile_kind == "separate":
                return outcome.unverified(
                    "browser_control",
                    f"the page opened at {result_url}, but "
                    f"{self.browser_name} was already running so its profile "
                    f"was locked - this window uses a separate profile where "
                    f"the user is NOT signed in to anything. Closing "
                    f"{self.browser_name} first would let their own profile be "
                    f"used",
                    opened=result_url, profile="separate")
            return outcome.done("browser_control", opened=result_url,
                                profile=self.profile_kind or "real",
                                verified=True)
        return outcome.failed(
            "browser_control",
            "the page stayed blank - the address may be wrong, or the site may "
            "not have answered", url=url)

    async def search(self, query: str, engine: str = "google") -> str:
        base = _SEARCH_ENGINES.get(engine.lower(), _SEARCH_ENGINES["google"])
        return await self.go_to(base + query.replace(" ", "+"))

    async def _page_fingerprint(self, page) -> tuple[str, str, str]:
        """Read a small page snapshot so clicks are not reported as verified blindly."""
        try:
            url = page.url
            title = await page.title()
            body = await page.locator("body").inner_text(timeout=1_500)
            return str(url), str(title), str(body)[:3_000]
        except Exception:
            return str(getattr(page, "url", "")), "", ""

    async def click(self, selector: str = None, text: str = None) -> str:
        page = await self._get_page()
        try:
            if text:
                locator = page.get_by_text(text, exact=False)
            elif selector:
                locator = page.locator(selector)
            else:
                return outcome.failed("browser_control", "no element was named to click")

            target, state, count = await _unique_actionable(locator)
            if state == "none":
                return outcome.failed(
                    "browser_control", "no visible, enabled control matched the requested target",
                    selector=selector or text,
                )
            if state == "ambiguous":
                return outcome.failed(
                    "browser_control",
                    "the click target is ambiguous; nothing was clicked. Give a more specific target.",
                    selector=selector or text, matches_at_least=count,
                )

            before = await self._page_fingerprint(page)
            await target.click(timeout=8_000)
            await page.wait_for_timeout(350)
            after = await self._page_fingerprint(page)
            if after != before:
                return outcome.done(
                    "browser_control", operation="click",
                    input_delivered=True, effect_verified=True, url=str(page.url),
                )
            return outcome.unverified(
                "browser_control",
                "the click input was delivered, but no page change was detected. "
                "Inspect the page before trying another click.",
                operation="click", input_delivered=True, effect_verified=False,
            )
        except PlaywrightTimeout:
            return outcome.failed(
                "browser_control",
                "no element matching that appeared on the page in time",
                selector=selector or text,
            )
        except Exception as exc:
            return outcome.failed("browser_control", f"Click error: {exc}")

    async def type_text(self, selector: str = None, text: str = "",
                        clear_first: bool = True) -> str:
        page = await self._get_page()
        try:
            locator = page.locator(selector) if selector else page.locator(":focus")
            target, state, count = await _unique_actionable(locator)
            if state != "one":
                return outcome.failed(
                    "browser_control",
                    "the target field is missing, disabled or ambiguous; nothing was typed",
                    selector=selector or ":focus", matches_at_least=count,
                )

            value = str(text)
            previous = ""
            if not clear_first:
                try:
                    previous = await target.input_value(timeout=2_000)
                except Exception:
                    previous = await target.text_content(timeout=2_000) or ""

            if clear_first:
                await target.fill(value, timeout=8_000)
                expected = value
            else:
                await target.type(value, delay=50, timeout=8_000)
                expected = str(previous) + value

            try:
                actual = await target.input_value(timeout=2_000)
            except Exception:
                actual = await target.text_content(timeout=2_000) or ""
            if actual == expected:
                return outcome.done(
                    "browser_control", operation="type", typed=True, verified=True
                )
            return outcome.unverified(
                "browser_control",
                "text input was sent, but field read-back did not match. "
                "Check the field before retrying.",
                operation="type", typed=True, verified=False,
            )
        except Exception as exc:
            return outcome.failed("browser_control", f"Type error: {exc}")

    async def scroll(self, direction: str = "down", amount: int = 500) -> str:
        page = await self._get_page()
        try:
            y = amount if direction == "down" else -amount
            await page.mouse.wheel(0, y)
            return f"Scrolled {direction}."
        except Exception as e:
            return f"Scroll error: {e}"

    async def press(self, key: str) -> str:
        page = await self._get_page()
        try:
            before = await self._page_fingerprint(page)
            await page.keyboard.press(key)
            await page.wait_for_timeout(250)
            after = await self._page_fingerprint(page)
            if after != before:
                return outcome.done(
                    "browser_control", operation="press", key=key,
                    input_delivered=True, effect_verified=True,
                )
            return outcome.unverified(
                "browser_control",
                "the key was sent, but no page change was detected. "
                "Check the page before repeating it.",
                operation="press", key=key, input_delivered=True,
                effect_verified=False,
            )
        except Exception as exc:
            return outcome.failed("browser_control", f"Key error: {exc}")

    async def get_text(self) -> str:
        page = await self._get_page()
        try:
            text = await page.inner_text("body")
            return text[:4_000]
        except Exception as e:
            return f"Could not get page text: {e}"

    async def get_url(self) -> str:
        page = await self._get_page()
        return page.url

    async def fill_form(self, fields: dict) -> str:
        page = await self._get_page()
        if not isinstance(fields, dict) or not fields:
            return outcome.failed("browser_control", "fill_form needs a non-empty fields object")

        # Resolve every field before typing into any of them. A later ambiguous
        # field must not leave a half-filled form behind.
        targets = []
        for selector, value in fields.items():
            try:
                target, state, count = await _unique_actionable(page.locator(selector))
            except Exception as exc:
                return outcome.failed(
                    "browser_control", f"could not inspect form field {selector!r}: {exc}"
                )
            if state != "one":
                return outcome.failed(
                    "browser_control",
                    f"form field {selector!r} is missing, disabled or ambiguous; no fields were changed",
                    selector=selector, matches_at_least=count,
                )
            targets.append((selector, target, str(value)))

        completed = []
        for selector, target, value in targets:
            try:
                await target.fill(value, timeout=8_000)
                try:
                    actual = await target.input_value(timeout=2_000)
                except Exception:
                    actual = await target.text_content(timeout=2_000) or ""
                if actual != value:
                    return outcome.unverified(
                        "browser_control",
                        f"field {selector!r} was filled but read-back did not match",
                        completed=completed, field=selector,
                    )
                completed.append(selector)
            except Exception as exc:
                return outcome.failed(
                    "browser_control", f"could not fill field {selector!r}: {exc}",
                    completed=completed, field=selector,
                )
        return outcome.done(
            "browser_control", operation="fill_form", verified=True, fields=completed
        )

    async def smart_click(self, description: str) -> str:
        page = await self._get_page()
        if not description or not description.strip():
            return outcome.failed("browser_control", "name the visible control to click")

        candidates = [
            ("button", page.get_by_role("button", name=description)),
            ("link", page.get_by_role("link", name=description)),
            ("searchbox", page.get_by_role("searchbox", name=description)),
            ("textbox", page.get_by_role("textbox", name=description)),
            ("menuitem", page.get_by_role("menuitem", name=description)),
            ("tab", page.get_by_role("tab", name=description)),
            ("text", page.get_by_text(description, exact=False)),
            ("placeholder", page.get_by_placeholder(description, exact=False)),
            ("label", page.get_by_label(description, exact=False)),
            ("accessible name", page.locator(
                f'[alt*="{description}" i],[title*="{description}" i],'
                f'[aria-label*="{description}" i]'
            )),
        ]
        for method, locator in candidates:
            target, state, count = await _unique_actionable(locator)
            if state == "none":
                continue
            if state == "ambiguous":
                return outcome.failed(
                    "browser_control",
                    f"more than one visible, enabled control matches {description!r}; "
                    "give a more specific description. Nothing was clicked.",
                    target=description, matched_by=method, matches_at_least=count,
                )
            try:
                before = await self._page_fingerprint(page)
                await target.click(timeout=5_000)
                await page.wait_for_timeout(350)
                after = await self._page_fingerprint(page)
                if after != before:
                    return outcome.done(
                        "browser_control", operation="smart_click",
                        target=description, matched_by=method,
                        input_delivered=True, effect_verified=True, url=str(page.url),
                    )
                return outcome.unverified(
                    "browser_control",
                    "the click input was delivered, but no page change was detected. "
                    "Inspect the page before trying another click.",
                    operation="smart_click", target=description,
                    matched_by=method, input_delivered=True, effect_verified=False,
                )
            except Exception as exc:
                return outcome.failed(
                    "browser_control",
                    f"found {description!r}, but the click failed: {exc}",
                    target=description, matched_by=method,
                )
        return outcome.failed(
            "browser_control",
            f"could not find a visible, enabled control matching {description!r}",
            target=description,
        )

    async def smart_type(self, description: str, text: str) -> str:
        page = await self._get_page()
        if not description or not description.strip():
            return outcome.failed("browser_control", "describe the visible text field before typing")

        candidates = [
            ("placeholder", page.get_by_placeholder(description, exact=False)),
            ("label", page.get_by_label(description, exact=False)),
            ("textbox", page.get_by_role("textbox", name=description)),
            ("searchbox", page.get_by_role("searchbox", name=description)),
            ("combobox", page.get_by_role("combobox", name=description)),
        ]
        for method, locator in candidates:
            target, state, count = await _unique_actionable(locator)
            if state == "none":
                continue
            if state == "ambiguous":
                return outcome.failed(
                    "browser_control",
                    f"more than one visible, enabled input matches {description!r}; "
                    "identify the field more precisely. Nothing was typed.",
                    target=description, matched_by=method, matches_at_least=count,
                )
            try:
                value = str(text)
                await target.fill(value, timeout=5_000)
                try:
                    actual = await target.input_value(timeout=2_000)
                except Exception:
                    actual = await target.text_content(timeout=2_000) or ""
                if actual == value:
                    return outcome.done(
                        "browser_control", operation="smart_type",
                        target=description, matched_by=method,
                        typed=True, verified=True,
                    )
                return outcome.unverified(
                    "browser_control",
                    "text was entered, but field read-back did not match. "
                    "Check the field before retrying.",
                    target=description, matched_by=method, typed=True, verified=False,
                )
            except Exception as exc:
                return outcome.failed(
                    "browser_control",
                    f"found the field matching {description!r}, but typing failed: {exc}",
                    target=description, matched_by=method,
                )
        return outcome.failed(
            "browser_control",
            f"could not find a visible, enabled input matching {description!r}",
            target=description,
        )

    async def new_tab(self, url: str = "") -> str:
        page = await self._get_page()
        ctx  = page.context
        new  = await ctx.new_page()
        self._page = new
        if url:
            return await self.go_to(url)
        return "New tab opened."

    async def close_tab(self) -> str:
        page = self._page
        if page and not page.is_closed():
            ctx   = page.context
            await page.close()
            pages = ctx.pages
            self._page = pages[-1] if pages else None
            return "Tab closed."
        return "No active tab to close."

    async def screenshot(self, path: str = None) -> str:
        page = await self._get_page()
        try:
            save_path = path or str(Path.home() / "Desktop" / "jarvis_screenshot.png")
            await page.screenshot(path=save_path, full_page=False)
            return f"Screenshot saved: {save_path}"
        except Exception as e:
            return f"Screenshot error: {e}"

    async def back(self) -> str:
        page = await self._get_page()
        try:
            await page.go_back(timeout=10_000)
            return f"Navigated back: {page.url}"
        except Exception as e:
            return f"Back error: {e}"

    async def forward(self) -> str:
        page = await self._get_page()
        try:
            await page.go_forward(timeout=10_000)
            return f"Navigated forward: {page.url}"
        except Exception as e:
            return f"Forward error: {e}"

    async def reload(self) -> str:
        page = await self._get_page()
        try:
            await page.reload(timeout=15_000)
            return f"Page reloaded: {page.url}"
        except Exception as e:
            return f"Reload error: {e}"

    async def close_browser(self) -> str:
        await self._async_close()
        return f"{self.browser_name} closed."

class _SessionRegistry:
    """Manages all active browser sessions."""

    def __init__(self):
        self._sessions:        dict[str, _BrowserSession] = {}
        self._active_browser:  str                        = ""
        self._lock             = threading.Lock()
        self._last_native_url: str                        = ""

    def has(self, browser_name: str | None = None) -> bool:
        """Is there an active automation session for this browser (or any)?"""
        with self._lock:
            if not browser_name:
                return bool(self._sessions)
            name = _ALIASES.get(browser_name.lower().strip(), browser_name.lower().strip())
            return name in self._sessions

    def note_native_url(self, url: str) -> None:
        self._last_native_url = url

    def pop_native_url(self) -> str:
        """Returns the last natively-opened URL once (consumed to avoid repeats)."""
        url, self._last_native_url = self._last_native_url, ""
        return url

    def _get_or_create(self, browser_name: str) -> _BrowserSession:
        with self._lock:
            if browser_name not in self._sessions:
                sess = _BrowserSession(browser_name)
                sess.start()
                self._sessions[browser_name] = sess
                print(f"[Registry] New session: {browser_name}")
            return self._sessions[browser_name]

    def get(self, browser_name: str | None = None) -> _BrowserSession:
        if not browser_name:
            browser_name = self._active_browser or _detect_default_browser()
        browser_name = _ALIASES.get(browser_name.lower().strip(), browser_name.lower().strip())
        sess = self._get_or_create(browser_name)
        self._active_browser = browser_name
        return sess

    def switch(self, browser_name: str) -> str:
        browser_name = _ALIASES.get(browser_name.lower().strip(), browser_name.lower().strip())
        self._get_or_create(browser_name)
        self._active_browser = browser_name
        return f"Active browser → {browser_name}"

    def close_one(self, browser_name: str) -> str:
        with self._lock:
            sess = self._sessions.pop(browser_name, None)
        if sess:
            sess.close()
            if self._active_browser == browser_name:
                self._active_browser = ""
            return f"{browser_name} closed."
        return f"No active session for: {browser_name}"

    def close_all(self) -> str:
        with self._lock:
            names    = list(self._sessions.keys())
            sessions = list(self._sessions.values())
            self._sessions.clear()
            self._active_browser = ""
        for s in sessions:
            try:
                s.close()
            except Exception:
                pass
        return "All browsers closed: " + (", ".join(names) if names else "none")

    def list_sessions(self) -> str:
        with self._lock:
            if not self._sessions:
                return "No active browser sessions."
            lines = []
            for name in self._sessions:
                marker = " ◀ active" if name == self._active_browser else ""
                lines.append(f"  • {name}{marker}")
            return "Open browsers:\n" + "\n".join(lines)


_registry = _SessionRegistry()

# Every action this tool answers to. One list, used by the failure message and
# by nothing else — it exists so that being told "that is not an action" also
# tells you what the actions ARE.
_ACTIONS = (
    "go_to", "search", "new_tab", "close_tab",
    "click", "smart_click", "type", "smart_type", "fill_form", "press",
    "scroll", "get_text", "get_url", "screenshot",
    "back", "forward", "reload",
    "switch", "list_browsers", "list_tabs", "switch_tab", "diagnose", "close", "close_all",
)


def _unknown_action(action: str) -> str:
    """Refuse an action this tool does not have, and say what it does have.

    THE OLD ANSWER WAS A SENTENCE, AND A SENTENCE IS NOT A FAILURE
        `f"Unknown browser action: '{action}'"` is a plain string. Nothing above
        this file could tell it apart from a success: it does not start with a
        status, so `outcome.is_problem` reads it as fine, the screen agent's
        loop counted the step as performed, and the assistant said the browser
        control function "couldn't understand the action" only because the model
        happened to read the English.

        Worse, it taught nothing. A caller told "unknown action 'open'" and
        nothing else has exactly one move available, which is to guess again.
        Observed doing precisely that: open, then "", then open.

    So this is a real failure with the valid list attached. A planner that
    reads it can correct itself on the next attempt instead of re-rolling.
    """
    return outcome.failed(
        "browser_control",
        f"there is no browser action called {action or '(empty)'!r}",
        valid_actions=", ".join(_ACTIONS))



def _native_desktop_action(action: str, params: dict, browser: str | None,
                           response=None, player=None, session_memory=None) -> str:
    """Operate the browser window the user already has open.

    This path deliberately uses Windows accessibility and real mouse/keyboard
    input. It never starts Playwright or a second browser profile. DOM selectors
    are available only in a JERVIS-owned automation session; the user's normal
    Chrome session is controlled through visible UI controls instead.
    """
    from actions.computer_control import computer_control as desktop
    from core import screenview, screenact

    target_app = browser or _detect_foreground_browser()
    if not target_app:
        return outcome.failed("browser_control", "No active browser could be identified. I will not guess the system default (which may be a different browser). Bring the intended browser to the front or specify browser='chrome', 'edge', etc.")
    target_app = _ALIASES.get(str(target_app).lower().strip(), str(target_app).lower().strip())
    focused = screenact.focus_app(target_app)
    if not focused.ok:
        return outcome.failed(
            "browser_control",
            f"Could not focus the user's existing {target_app} window: {focused.error}. "
            "No new browser profile was opened."
        )

    # A successful focus API call is not proof that the requested browser won.
    # Read the actual foreground process back before sending any mouse/keyboard
    # input; in particular, never let a Chrome request drift onto Microsoft Edge.
    try:
        actual_view = screenview.look(budget_s=1.2, allow_ocr=False)
        actual_browser = _browser_from_window(
            str(getattr(actual_view, "app", "") or ""),
            str(getattr(actual_view, "title", "") or ""),
        )
    except Exception as exc:
        return outcome.unverified(
            "browser_control",
            f"focused {target_app}, but could not verify the foreground browser "
            f"({type(exc).__name__}: {exc}); no input was sent",
            browser=target_app,
        )
    if actual_browser != target_app:
        return outcome.failed(
            "browser_control",
            f"requested {target_app}, but the foreground window is "
            f"{actual_browser or 'not a recognised browser'}; no input was sent",
            requested_browser=target_app,
            actual_browser=actual_browser or "unknown",
        )

    def run(action_name, **values):
        return desktop(
            parameters={"action": action_name, "target_app": target_app, **values},
            response=response, player=player, session_memory=session_memory,
        )

    if action in ("smart_click", "click"):
        description = str(params.get("description") or params.get("text") or "").strip()
        if not description:
            return outcome.failed(
                "browser_control",
                "the user's open browser is controlled by visible labels; supply "
                "the exact button, link or field text with smart_click")
        if action == "click" and params.get("selector"):
            return outcome.failed(
                "browser_control",
                "CSS selectors cannot target the user's ordinary Chrome window. "
                "Use smart_click with the visible control label instead.")
        return run("screen_click", description=description)

    if action in ("smart_type", "type"):
        description = str(params.get("description") or params.get("text_target") or "").strip()
        value = str(params.get("text") or "")
        if not description:
            return outcome.failed(
                "browser_control",
                "to type in the user's browser, supply the visible field label "
                "in description; no typing was attempted")
        clicked = run("screen_click", description=description)
        if outcome.is_problem(clicked):
            return clicked
        return run("smart_type", text=value, clear_first=bool(params.get("clear_first", True)))

    if action == "press":
        return run("press", key=params.get("key", "Enter"))

    if action == "scroll":
        return run("scroll", direction=params.get("direction", "down"),
                   amount=int(params.get("amount", 3)))

    if action == "screenshot":
        return run("screenshot", path=params.get("path"))

    if action in ("back", "forward", "reload", "close_tab", "new_tab"):
        chord = {
            "back": "alt+left", "forward": "alt+right",
            "reload": "ctrl+r", "close_tab": "ctrl+w",
            "new_tab": "ctrl+t",
        }[action]
        return run("hotkey", keys=chord)

    if action == "get_url":
        old_clip = ""
        try:
            import pyperclip
            old_clip = pyperclip.paste()
            focused = screenact.focus_app(target_app)
            if not focused.ok:
                return outcome.failed("browser_control", focused.error)
            screenact.press("ctrl+l")
            screenact.press("ctrl+c")
            time.sleep(0.12)
            url = str(pyperclip.paste() or "").strip()
            pyperclip.copy(old_clip)
            if url.startswith(("http://", "https://")):
                return outcome.done("browser_control", url=url, source="active browser")
            return outcome.unverified(
                "browser_control", "the active browser address could not be read",
                browser=target_app)
        except Exception as exc:
            try:
                import pyperclip
                pyperclip.copy(old_clip)
            except Exception:
                pass
            return outcome.failed(
                "browser_control", f"could not read the active browser address: {exc}")

    if action == "get_text":
        focused = screenact.focus_app(target_app)
        if not focused.ok:
            return outcome.failed("browser_control", focused.error)
        view = screenview.look(budget_s=2.5, allow_ocr=True)
        if view.source == "self" or not view.elements:
            return outcome.unverified(
                "browser_control",
                view.reason or "the active browser did not expose readable page text",
                browser=target_app, title=view.title)
        rows = []
        for el in view.elements[:100]:
            label = str(getattr(el, "name", "") or getattr(el, "value", "")).strip()
            if label and label not in rows:
                rows.append(label)
        return "\n".join(rows) if rows else outcome.unverified(
            "browser_control", "no readable page text was exposed by the active browser")

    if action == "fill_form":
        fields = params.get("fields") or {}
        if not isinstance(fields, dict) or not fields:
            return outcome.failed("browser_control", "fill_form needs a non-empty fields object")
        results = []
        for label, value in fields.items():
            clicked = run("screen_click", description=str(label))
            if outcome.is_problem(clicked):
                return clicked
            typed = run("smart_type", text=str(value), clear_first=True)
            if outcome.is_problem(typed):
                return typed
            results.append(str(label))
        return outcome.unverified(
            "browser_control",
            "entered values into the visible fields but did not submit the form",
            fields=results)

    return outcome.failed(
        "browser_control",
        f"{action!r} is not supported in the user's existing browser window. "
        "No separate browser was opened.")





def _native_browser_action_with_debug(
    action: str, params: dict, browser: str | None,
    response=None, player=None, session_memory=None,
) -> str:
    """Run native browser control; diagnose failures and safely re-evaluate once."""
    result = _native_desktop_action(
        action, params, browser, response=response, player=player,
        session_memory=session_memory,
    )
    if not outcome.is_problem(result):
        return result

    try:
        from actions.diagnostics import diagnostics
        report = diagnostics({"mode": "browser_debug"}, player=player)
    except Exception as exc:
        report = f"Automatic native browser diagnostics failed: {type(exc).__name__}: {exc}"

    # Retry only a click that Windows explicitly refused before input delivery.
    # An unverified click may already have landed and must never be repeated.
    if (action in {"click", "smart_click"}
            and str(result).startswith("status=failed ")
            and "input_delivered=true" not in str(result).lower()):
        retry = _native_desktop_action(
            action, params, browser, response=response, player=player,
            session_memory=session_memory,
        )
        if str(retry).startswith("status=done "):
            return retry + "\nAutomatic browser diagnosis ran before a fresh, verified retry."
        return str(retry) + "\nAutomatic native browser diagnosis (read-only):\n" + str(report)[:9000]

    return str(result) + "\nAutomatic native browser diagnosis (read-only):\n" + str(report)[:9000]


def _request_browser_confirmation(title: str, detail: str, run, player=None) -> str:
    """Use the UI-owned confirmation token; never trust a model-supplied confirmed flag."""
    try:
        from core import confirm as confirm_gate
        if confirm_gate.pending_title():
            return outcome.failed(
                "browser_control",
                "Another confirmation is already pending. Wait for the user to resolve it first.",
            )

        def report(result: str) -> None:
            try:
                say = getattr(player, "request_say", None)
                if callable(say):
                    say(
                        "A browser action the user approved has finished. "
                        f"Result: {result}. Tell the user accurately and briefly; "
                        "do not claim success if it failed."
                    )
            except Exception:
                pass
            try:
                log = getattr(player, "write_log", None)
                if callable(log):
                    log("SYS: Browser confirmation result: " + str(result)[:400])
            except Exception:
                pass

        return confirm_gate.request(
            key="browser_control",
            title=title,
            detail=detail,
            run=run,
            report=report,
        )
    except Exception as exc:
        return outcome.failed(
            "browser_control",
            f"Could not open the permission gate ({type(exc).__name__}: {exc}). Nothing was done.",
        )


def _label_requires_confirmation(label: str) -> bool:
    words = {
        "send", "publish", "delete", "remove", "pay", "purchase", "buy",
        "transfer", "submit", "share", "upload", "confirm",
    }
    normal = " ".join(str(label or "").lower().replace("_", " ").replace("-", " ").split())
    tokens = set(normal.split())
    return bool(tokens & words) or normal in {"post", "publish post"}



def browser_control(
    parameters:    dict = None,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    params  = parameters or {}
    action  = params.get("action", "").lower().strip()
    browser = params.get("browser", "").lower().strip() or None
    result  = _unknown_action(action)

    if action == "switch":
        target = browser or params.get("target", "").lower().strip()
        if not target:
            result = outcome.failed("browser_control", "Please specify a browser.")
        else:
            target = _ALIASES.get(target, target)
            _registry._active_browser = target
            result = outcome.done(
                "browser_control", browser=target,
                mode="existing desktop window; no separate profile will be launched")
        _log(player, result)
        return result

    if action == "list_browsers":
        result = _registry.list_sessions()
        _log(player, result)
        return result

    if action in {"diagnose", "debug"}:
        from actions.diagnostics import diagnostics
        # The user's direct "debug browser" command is explicit consent for
        # read-only browser inspection. Do not ask for a second app-access
        # confirmation; diagnostics never clicks, types, navigates or edits.
        result = diagnostics({"mode": "browser_debug"}, player=player)
        _log(player, result)
        return result

    if action in ("close", "close_all") and not _registry.has(browser if action == "close" else None):
        # "Close my browser windows" reached this tool, which only ever closes
        # windows it opened itself - and there are none. Answering "All
        # browsers closed: none" left the user's browser open and the model
        # believing it was done (bench 2026-11-03, half the runs). Said
        # plainly, with the call that does it: the model makes it next.
        name = browser or _registry._active_browser or _detect_default_browser()
        result = outcome.failed(
            "browser_control",
            "this tool closes only windows it opened itself, and it has none open. "
            f"To close the user's own browser, call computer_control with "
            f"action='close_app' and app_name='{name}' now",
            browser=name)
        _log(player, result)
        return result

    if action == "close_all":
        result = _registry.close_all()
        _log(player, result)
        return result

    if action == "close":
        target = browser or _registry._active_browser
        result = _registry.close_one(target) if target else "No browser specified."
        _log(player, result)
        return result

    # ── Navigation is ALWAYS native ──────────────────────────────────────────
    # go_to / search / new_tab open the site in the user's own browser —
    # their own profile, logged-in accounts and start page; exactly as if the
    # user had opened it themselves. A controlled window with about:blank never
    # opens here. The only exception: if an automation flow is already running,
    # navigation continues in that window (so multi-step tasks aren't split).
    if action in ("go_to", "search", "new_tab"):
        if _registry.has(browser):
            sess = _registry.get(browser)
            try:
                if action == "search":
                    query = str(params.get("query", "") or "")
                    destination = _site_url_from_intent(query)
                    if destination:
                        result = sess.run(sess.go_to(destination))
                    else:
                        result = sess.run(sess.search(query, params.get("engine", "google")))
                elif action == "new_tab":
                    result = sess.run(sess.new_tab(params.get("url", "")))
                else:
                    result = sess.run(sess.go_to(params.get("url", "")))
            except concurrent.futures.TimeoutError:
                result = f"Browser action '{action}' timed out (60s)."
            except Exception as e:
                result = f"Browser error ({action}): {e}"
            _log(player, result)
            return result

        if action == "search":
            query = str(params.get("query", "") or "")
            nav_url = _site_url_from_intent(query)
            if not nav_url:
                base = _SEARCH_ENGINES.get(
                    params.get("engine", "google").lower(), _SEARCH_ENGINES["google"])
                nav_url = base + query.replace(" ", "+")
        else:
            nav_url = params.get("url", "").strip()

        if action == "new_tab" and not nav_url:
            # Starting chrome.exe again does not reliably create a new tab in
            # the already-running user's window. Focus and verify the named
            # browser, then send the actual Ctrl+T shortcut.
            target = browser or _detect_foreground_browser()
            if target and appidentity.running(target):
                result = _native_desktop_action(
                    "new_tab", params, target, response=response,
                    player=player, session_memory=session_memory,
                )
            else:
                result = _open_native("", target)
        else:
            result = _open_native(nav_url, browser)
        # Remembered unless it outright FAILED. `unverified` is now the normal
        # answer for a native open - the browser does not report back - and
        # treating that as a problem would stop the automation session ever
        # resuming the page the user is actually looking at.
        if nav_url and not result.startswith(f"status={outcome.FAILED} "):
            _registry.note_native_url(_normalize_url(nav_url))
        if outcome.is_problem(result):
            try:
                from actions.diagnostics import diagnostics
                report = diagnostics({"mode": "browser_debug"}, player=player)
                result = str(result) + "\nAutomatic native browser diagnosis (read-only):\n" + str(report)[:9000]
            except Exception as exc:
                result = str(result) + f"\nAutomatic browser diagnostics unavailable: {type(exc).__name__}: {exc}"
        _log(player, result)
        return result

    # ── Existing user browser: never create a second profile for UI work ────
    # If no JERVIS-owned session already exists, interact with the foreground
    # Chrome/Edge window through the real desktop controls and accessibility tree.
    # This preserves the user's signed-in profile and visible browser session.
    if not _registry.has(browser):
        if action in ("click", "smart_click"):
            target = str(params.get("description") or params.get("text") or "")
            if _label_requires_confirmation(target):
                def run_native_approved():
                    approved_result = _native_browser_action_with_debug(
                        action, params, browser, response=response, player=player,
                        session_memory=session_memory)
                    _log(player, approved_result)
                    return approved_result
                return _request_browser_confirmation(
                    title="Confirm browser action",
                    detail="JERVIS wants to activate " + repr(target) + " in the browser. This may send, publish, delete, share or submit data.",
                    run=run_native_approved,
                    player=player,
                )
        result = _native_browser_action_with_debug(
            action, params, browser, response=response, player=player,
            session_memory=session_memory)
        _log(player, result)
        return result

    # ── Interactive actions in an explicitly existing JERVIS session ─────────
    if action in ("click", "smart_click"):
        target = str(params.get("description") or params.get("text") or "")
        if _label_requires_confirmation(target):
            def run_playwright_approved():
                approved_session = _registry.get(browser)
                if action == "smart_click":
                    return approved_session.run(approved_session.smart_click(target))
                return approved_session.run(
                    approved_session.click(params.get("selector"), params.get("text"))
                )
            return _request_browser_confirmation(
                title="Confirm browser action",
                detail="JERVIS wants to activate " + repr(target) + " in the browser. This may send, publish, delete, share or submit data.",
                run=run_playwright_approved,
                player=player,
            )

    try:
        sess = _registry.get(browser)
    except Exception as e:
        result = f"Could not start browser session: {e}"
        _log(player, result)
        return result

    try:
        last = _registry.pop_native_url()
        if last:
            try:
                sess.run(sess.go_to(last))
            except Exception as e:
                print(f"[Browser] Could not resume last page ({last}): {e}")

        if action == "click":
            result = sess.run(sess.click(params.get("selector"), params.get("text")))
        elif action == "type":
            result = sess.run(sess.type_text(
                params.get("selector"), params.get("text", ""), params.get("clear_first", True)))
        elif action == "scroll":
            result = sess.run(sess.scroll(params.get("direction", "down"), int(params.get("amount", 500))))
        elif action == "fill_form":
            result = sess.run(sess.fill_form(params.get("fields", {})))
        elif action == "smart_click":
            result = sess.run(sess.smart_click(params.get("description", "")))
        elif action == "smart_type":
            result = sess.run(sess.smart_type(params.get("description", ""), params.get("text", "")))
        elif action == "get_text":
            result = sess.run(sess.get_text())
        elif action == "get_url":
            result = sess.run(sess.get_url())
        elif action == "press":
            result = sess.run(sess.press(params.get("key", "Enter")))
        elif action == "close_tab":
            result = sess.run(sess.close_tab())
        elif action == "screenshot":
            result = sess.run(sess.screenshot(params.get("path")))
        elif action == "back":
            result = sess.run(sess.back())
        elif action == "forward":
            result = sess.run(sess.forward())
        elif action == "reload":
            result = sess.run(sess.reload())
        else:
            result = _unknown_action(action)

    except concurrent.futures.TimeoutError:
        result = f"Browser action '{action}' timed out (60s)."
    except Exception as e:
        result = f"Browser error ({action}): {e}"

    _log(player, result)
    return result


def _log(player, text: str):
    # ONE line, once. This printed the same string twice whenever a player was
    # attached - which is always, in the real app - and the second copy read in
    # the terminal like a second navigation. "Opened in operagx: <url>" twice in
    # a row looks exactly like the browser being opened twice, and time was
    # spent looking for a double-open that had never happened.
    print(f"[Browser] {str(text)[:80]}")


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "browser_control",
    "description": (
        "Controls the user's browser: open an address, search, click, type, "
        "scroll, read accessible page text, manage tabs, go back and forward. "
        "NAVIGATION INTENT: if the user says 'open Blogger', 'find the Blogger website', "
        "'search for Blogger website in Chrome', or equivalent wording naming a website, "
        "navigate directly to its known canonical home URL (Blogger is "
        "https://www.blogger.com/). Do NOT run a search-engine query for a site name "
        "when the user is asking to open/visit that site's website. Use action='search' "
        "only for information the user wants to search for, not as a substitute for opening "
        "a named website. Known canonical destinations are resolved before search. "
        "In a JERVIS-owned Playwright session it can inspect the page DOM. In "
        "the user's existing browser profile it uses native Windows screen "
        "inspection, accessibility, mouse and keyboard. It reads the page before "
        "acting and checks the result afterward. When an action fails, it runs "
        "native read-only browser diagnostics and safely re-evaluates the target; "
        "it never depends on a browser extension or opens a second profile. "
        "Never create a second browser profile. When the user says 'debug browser' "
        "or 'diagnose browser', call action='debug' (or 'diagnose'): this is an explicit, "
        "read-only inspection command that checks visible browser windows, accessibility, "
        "page errors through native Windows process/window inspection and UI "
        "Automation only. It must not ask for a second browser-access approval, "
        "and it must never click, type, navigate, reload or change settings. "
        "NOT FOR PLAYING A VIDEO OR SONG - on YouTube too, and in Chrome or any "
        "browser: that is video_player (where='browser' for the user's own "
        "browser); it finds the video itself instead of leaving a page of "
        "results. 'close' and 'close_all' close only windows THIS tool opened; "
        "to close the user's own browser or its windows, use computer_control "
        "action='close_app'. "
        "IMPORTANT BROWSER TARGET RULE: when the user names a browser (especially "
        "Chrome or Edge), ALWAYS set the 'browser' parameter to that exact browser. "
        "Never infer a different browser from the foreground window or system default. "
        "If the named browser cannot be found or focused and verified, fail clearly; "
        "never substitute Edge for Chrome or Chrome for Edge. "
        "When the user does not name a browser, use the current foreground browser. "
        "IMPORTANT: use the user's already-open browser window and its real "
        "signed-in profile. Navigation opens URLs through the operating system "
        "so Chrome reuses its existing profile. Click/type/scroll actions use "
        "the real desktop mouse, keyboard and accessibility tree. Never start "
        "a second browser or a JERVIS blank profile when Chrome is already open. "
        "If the browser is not running, opening a URL launches the normal browser "
        "profile. 'Open Chrome and go to YouTube' is ONE call to this tool. "
        "NEVER INVENT AN ADDRESS. Only pass a url you actually know. Anything "
        "belonging to the user personally - their own channel, profile, "
        "account page, inbox or playlist - has an address you do NOT know, and "
        "guessing a path produces an error page that looks like a working one. "
        "When the exact address is not known: open the site's own address "
        "(youtube.com, instagram.com) and get to the rest with smart_click on "
        "what the page shows, or use action='search', or ask the user. A "
        "guessed path is never acceptable. "
        "BLOGGER CONTENT WORKFLOW: for movie-post tasks, research the movie description " 
        "with web_search and gather poster/artwork with web_search mode='images'. Use the " 
        "direct image URL (not the source/search page URL) in Blogger's Insert image > By URL " 
        "dialog. Add the researched description to the post body, insert the image, then " 
        "re-inspect the editor to verify both. The browser bridge searches accessible frames " 
        "as well as the top page, which matters for embedded rich-text editors. Do not merely " 
        "return image links or ask whether to insert content the user already requested. " 
        "TO CLICK OR TYPE ON A PAGE, PREFER action='smart_click' or "
        "action='smart_type' with a 'description' of what the thing SAYS on "
        "screen - the visible label, in the page's own language. They search "
        "the page by role, label, placeholder and text and find it. Plain "
        "'click' with a 'selector' needs a CSS selector that is exactly right "
        "for that site's markup, which is not something to guess at; use it "
        "only when the selector is known. "
        "For a multi-step page task, perform one bounded action at a time and "
        "read the page again after each action. Failed native actions trigger "
        "automatic read-only browser diagnostics. Read that report and choose "
        "a corrected action; the tool retries a click only when Windows confirms "
        "the first attempt sent no input. Never repeat an unverified click. "
        "Read the status it returns. 'done' means it was confirmed - for an "
        "open, the url reported back is the page's OWN address, so if it "
        "differs from what was asked for the site redirected and the user "
        "should be told. 'unverified' means the address was handed to a browser "
        "that does not report back: whether the page loaded, redirected or does "
        "not exist is unknown, so say it was opened but NOT confirmed and never "
        "that the page is up. 'failed' means nothing happened."
    ),
    "brief": (
        "Controls the user's existing browser profile with native Windows screen, accessibility, mouse and keyboard control; automatically diagnoses browser-action failures and safely re-evaluates targets."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "go_to | search | new_tab | smart_click | smart_type | press | scroll | get_text | get_url | screenshot | back | forward | reload | list_tabs | switch_tab | diagnose/debug | switch. Uses the active browser and signed-in profile. All existing-browser interaction uses native Windows UI Automation, screen inspection, mouse and keyboard. Deep console/network/DOM diagnostics use a separate read-only native DevTools connection only when the running browser already exposes one."
            },
            "browser": {
                "type": "STRING",
                "description": "Explicit target browser: chrome | edge | firefox | opera | operagx | brave | vivaldi | safari. REQUIRED whenever the user names a browser. Never substitute another browser. Omit only when the user did not specify one."
            },
            "url": {
                "type": "STRING",
                "description": "URL for go_to / new_tab action"
            },
            "query": {
                "type": "STRING",
                "description": "Search query for search action"
            },
            "engine": {
                "type": "STRING",
                "description": "Search engine: google | bing | duckduckgo | yandex (default: google)"
            },
            "selector": {
                "type": "STRING",
                "description": "CSS selector for click/type"
            },
            "text": {
                "type": "STRING",
                "description": "Text to click or type"
            },
            "description": {
                "type": "STRING",
                "description": "Element description for smart_click/smart_type"
            },
            "direction": {
                "type": "STRING",
                "description": "up | down for scroll"
            },
            "amount": {
                "type": "INTEGER",
                "description": "Scroll amount in pixels (default: 500)"
            },
            "key": {
                "type": "STRING",
                "description": "Key name for press action (e.g. Enter, Escape, F5)"
            },
            "path": {
                "type": "STRING",
                "description": "Save path for screenshot"
            },
            "tab_id": {
                "type": "INTEGER",
                "description": "Tab ID from list_tabs for switch_tab"
            },
            "incognito": {
                "type": "BOOLEAN",
                "description": "Open in private/incognito mode"
            },
            "clear_first": {
                "type": "BOOLEAN",
                "description": "Clear field before typing (default: true)"
            }
        },
        "required": [
            "action"
        ]
    },
    "handler": browser_control,
}
