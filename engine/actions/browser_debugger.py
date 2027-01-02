"""Native Chromium DevTools diagnostics for an already-running browser.

This module never launches a browser, creates a profile, navigates a page, or
changes browser settings. It only attaches when the user's existing Chromium
process already exposes a loopback DevTools endpoint. If no endpoint exists,
the report says so and the native Windows UI/process diagnostics still run.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from collections import deque
from urllib.parse import urlsplit, urlunsplit

_BROWSER_EXES = {
    "chrome.exe", "msedge.exe", "brave.exe", "opera.exe", "vivaldi.exe",
    "chromium.exe", "chrome", "msedge", "brave", "opera", "vivaldi", "chromium",
}
_MAX_EVENTS = 80


def _safe_url(value: object) -> str:
    """Drop query strings/fragments because they can contain session tokens."""
    raw = str(value or "")
    try:
        parts = urlsplit(raw)
        if parts.scheme not in {"http", "https", "ws", "wss"}:
            return raw[:300]
        # Never echo URL user-info: it can contain credentials even when
        # query strings and fragments have been removed.
        host = parts.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        port = f":{parts.port}" if parts.port else ""
        return urlunsplit((parts.scheme, host + port, parts.path, "", ""))[:500]
    except Exception:
        return raw[:300]


def _safe_diagnostic_text(value: object) -> str:
    """Redact URL credentials/query strings and common secret assignments in event text."""
    text = str(value or "")[:2000]

    def clean_url(match):
        raw = match.group(0)
        suffix = ""
        while raw and raw[-1] in ".,;:!?)]}":
            suffix = raw[-1] + suffix
            raw = raw[:-1]
        return _safe_url(raw) + suffix

    text = re.sub(r"https?://[^\s\"'<>]+", clean_url, text, flags=re.IGNORECASE)
    text = re.sub(
        r"(?i)\b(authorization\s*[:=]\s*bearer\s+)[^\s,;]+",
        r"\1[REDACTED]",
        text,
    )
    text = re.sub(
        r"(?i)\b(token|access_token|refresh_token|api[_-]?key|password|passwd|secret|session|client_secret|code)(\s*[=:]\s*)[^\s&;,]+",
        r"\1\2[REDACTED]",
        text,
    )
    return text[:2000]


def _devtools_endpoints() -> list[str]:
    """Find only DevTools ports explicitly exposed by existing browser processes."""
    try:
        import psutil
    except Exception:
        return []
    endpoints: list[str] = []
    for proc in psutil.process_iter(["name", "cmdline"]):
        try:
            info = proc.info or {}
            name = str(info.get("name") or "").lower()
            if name not in _BROWSER_EXES:
                continue
            args = [str(arg) for arg in (info.get("cmdline") or [])]
            for arg in args:
                match = re.fullmatch(r"--remote-debugging-port=(\d{1,5})", arg.strip())
                if not match:
                    continue
                port = int(match.group(1))
                if 1 <= port <= 65535:
                    endpoint = f"http://127.0.0.1:{port}"
                    if endpoint not in endpoints:
                        endpoints.append(endpoint)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        except Exception:
            continue
    return endpoints[:12]


def _probe(endpoint: str) -> dict | None:
    request = urllib.request.Request(
        endpoint + "/json/version",
        headers={"Accept": "application/json", "User-Agent": "JERVIS-native-diagnostics"},
    )
    try:
        with urllib.request.urlopen(request, timeout=1.2) as response:
            if response.status != 200:
                return None
            data = json.loads(response.read(65536).decode("utf-8", "replace"))
            return data if isinstance(data, dict) and data.get("webSocketDebuggerUrl") else None
    except (OSError, ValueError, urllib.error.URLError):
        return None


def _page_snapshot(page) -> dict:
    """Read structural health and performance counters; never read form values."""
    return page.evaluate("""() => {
      const images = [...document.images];
      const brokenImages = images.filter(i => i.complete && i.naturalWidth === 0);
      const forms = [...document.forms];
      const controls = [...document.querySelectorAll(
        'input,textarea,select,button,[contenteditable="true"]'
      )];
      const invisibleControls = controls.filter(el => {
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        return r.width <= 0 || r.height <= 0 || s.display === 'none' ||
               s.visibility === 'hidden';
      });
      const resources = performance.getEntriesByType('resource');
      const safeResourceName = value => {
        try {
          const u = new URL(value, location.href);
          return (u.origin + u.pathname).slice(0, 300);
        } catch (_) {
          return String(value || '').split(/[?#]/, 1)[0].slice(0, 300);
        }
      };
      // Resource Timing keeps completed-request evidence after the request
      // event has passed. This catches HTTP failures from before JERVIS
      // attached its live CDP listeners, when the browser exposes the status.
      const failedResources = resources
        .filter(r => Number(r.responseStatus || 0) >= 400)
        .slice(-30)
        .map(r => ({name: safeResourceName(r.name),
                    status: Number(r.responseStatus || 0),
                    duration_ms: Math.round(r.duration)}));
      const slowResources = resources
        .filter(r => r.duration >= 1500)
        .slice(-20)
        .map(r => ({name: safeResourceName(r.name),
                    duration_ms: Math.round(r.duration),
                    transfer_bytes: r.transferSize || 0}));
      return {
        title: document.title || '',
        url: location.href,
        ready_state: document.readyState,
        html_bytes: document.documentElement ? document.documentElement.outerHTML.length : 0,
        images: images.length,
        broken_images: brokenImages.slice(0, 20).map(i => i.currentSrc || i.src).map(s => safeResourceName(s)),
        forms: forms.length,
        controls: controls.length,
        invisible_controls: invisibleControls.length,
        resource_count: resources.length,
        failed_resources: failedResources,
        slow_resources: slowResources,
        dom_content_loaded_ms: Math.round(performance.timing.domContentLoadedEventEnd - performance.timing.navigationStart) || 0,
        load_complete_ms: Math.round(performance.timing.loadEventEnd - performance.timing.navigationStart) || 0
      };
    }""".replace("\n", " "))


def _diagnostic_hints(events: list[dict], snapshots: list[dict]) -> list[str]:
    """Translate observed browser evidence into cautious, actionable next checks."""
    hints = []
    statuses = []
    text_blob = []
    for event in events:
        if event.get("kind") == "http_error":
            try:
                statuses.append(int(event.get("status", 0)))
            except (TypeError, ValueError):
                pass
        text_blob.append(" ".join(str(v) for v in event.values()).lower())
    for snapshot in snapshots:
        for resource in snapshot.get("failed_resources") or []:
            try:
                statuses.append(int(resource.get("status", 0)))
            except (TypeError, ValueError):
                pass
    combined = " ".join(text_blob)

    if any(code == 401 for code in statuses):
        hints.append("HTTP 401 observed: the site or API rejected an unauthenticated request; check whether the user is signed in and whether the session expired.")
    if any(code == 403 for code in statuses):
        hints.append("HTTP 403 observed: the server refused access; check account permissions, site policy, or request origin.")
    if any(code == 404 for code in statuses):
        hints.append("HTTP 404 observed: at least one requested page or resource was not found; check the URL, route, and deployed asset paths.")
    if any(code == 429 for code in statuses):
        hints.append("HTTP 429 observed: the service is rate-limiting requests; reduce request frequency and check its published limits.")
    if any(code >= 500 for code in statuses):
        hints.append("HTTP 5xx observed: the remote server or an upstream service returned an error; compare with the service status and retry after the server recovers.")
    if any(code == 0 for code in statuses):
        hints.append("A response with status 0 was recorded; verify the browser's network error details because this alone does not identify the cause.")
    if any(marker in combined for marker in ("err_name_not_resolved", "name_not_resolved", "dns")):
        hints.append("DNS-related failure text observed: check the hostname, DNS resolution, and network connection.")
    if any(marker in combined for marker in ("err_cert", "certificate", "ssl")):
        hints.append("TLS/certificate-related failure text observed: check the certificate validity, system clock, and trusted certificate chain.")
    if any(marker in combined for marker in ("cors", "cross-origin")):
        hints.append("Cross-origin policy text observed: check the server's CORS response headers and the requesting origin.")
    if any(marker in combined for marker in ("typeerror", "referenceerror", "syntaxerror", "javascript_exception")):
        hints.append("JavaScript exception text observed: inspect the first application stack frame and the script/version that produced it.")
    if not hints and (events or any(s.get("failed_resources") for s in snapshots)):
        hints.append("Failures were observed, but the captured evidence does not identify a single cause; inspect the specific resource and its initiator before changing code.")
    if not hints:
        hints.append("No actionable browser failure signature was captured in this short read-only sample; this does not prove the site is error-free.")
    return ["Likely causes / next checks:"] + ["  - " + hint for hint in hints[:8]]



def _browser_recovery_plan(events: list[dict], snapshots: list[dict]) -> list[str]:
    """Recommend a reversible next step from captured browser evidence."""
    statuses = []
    event_text = []
    for event in events:
        event_text.append(" ".join(str(v) for v in event.values()).casefold())
        if event.get("kind") == "http_error":
            try:
                statuses.append(int(event.get("status", 0)))
            except (TypeError, ValueError):
                pass
    for snapshot in snapshots:
        for resource in snapshot.get("failed_resources") or []:
            try:
                statuses.append(int(resource.get("status", 0)))
            except (TypeError, ValueError):
                pass
        event_text.extend(
            str(resource.get("name", "")).casefold()
            for resource in (snapshot.get("failed_resources") or [])
        )
    combined = " ".join(event_text)
    plan = ["Browser recovery plan (diagnosis only; no page or browser state was changed):"]

    if any(code == 401 for code in statuses):
        plan.extend([
            "  1. Check whether the affected site session has expired; use the site's normal sign-in flow if needed.",
            "  2. Do not ask JERVIS to read, copy, or expose passwords, cookies, or session tokens.",
        ])
    elif any(code == 403 for code in statuses):
        plan.extend([
            "  1. Check account permissions and the site's access policy for the affected resource.",
            "  2. Do not attempt to bypass the site's access controls or security challenge.",
        ])
    elif any(code == 429 for code in statuses):
        plan.extend([
            "  1. Pause repeated requests and respect the service's rate limits.",
            "  2. Retry only after an appropriate wait; avoid automated rapid refresh loops.",
        ])
    elif any(code >= 500 for code in statuses):
        plan.extend([
            "  1. Treat this as a server/upstream failure unless further evidence points elsewhere.",
            "  2. Preserve form work locally if possible and retry after the service recovers.",
        ])
    elif any(code == 404 for code in statuses):
        plan.extend([
            "  1. Verify the affected URL and whether the page or asset was moved or removed.",
            "  2. Avoid changing browser settings to fix a missing server resource.",
        ])
    elif any(marker in combined for marker in ("err_cert", "certificate", "ssl")):
        plan.extend([
            "  1. Check the system clock and the site's certificate status.",
            "  2. Do not bypass certificate warnings or weaken browser security.",
        ])
    elif any(marker in combined for marker in ("err_name_not_resolved", "dns", "name_not_resolved")):
        plan.extend([
            "  1. Verify the hostname and general network/DNS connectivity.",
            "  2. Recheck the same address after connectivity is restored; do not reset browser data.",
        ])
    elif any(marker in combined for marker in ("javascript_exception", "typeerror", "referenceerror", "syntaxerror")):
        plan.extend([
            "  1. Identify the first application stack frame and the script/resource that raised the exception.",
            "  2. If this is your own site, fix that specific source and reload only after preserving unsaved work.",
        ])
    elif any(event.get("kind") in {"request_failed", "page_inspection_failed"} for event in events):
        plan.extend([
            "  1. Inspect the failing request's resource and initiator to distinguish network, policy, and app errors.",
            "  2. Do not repeat form submissions or destructive page actions while the cause is unknown.",
        ])
    else:
        plan.extend([
            "  1. The capture did not establish a safe automatic repair; reproduce the issue and capture the exact failing step.",
            "  2. Preserve unsaved page content before any reload, tab close, cache clear, or browser restart.",
        ])
    return plan

def inspect_existing_browser(capture_seconds: float = 2.0) -> list[str]:
    """Collect native CDP console/network/page/performance evidence read-only."""
    endpoints = _devtools_endpoints()
    if not endpoints:
        return [
            "Native Chromium DevTools: NOT EXPOSED by the currently running browser.",
            "JERVIS did not relaunch the browser, change its profile, or take over another debugging session.",
            "Console/network/DOM-level capture requires the existing browser process to have a loopback --remote-debugging-port endpoint.",
            "Native Windows UI Automation, visible-page error detection, process health and Windows crash logs remain available below.",
        ]

    selected = None
    metadata = None
    for endpoint in endpoints:
        metadata = _probe(endpoint)
        if metadata:
            selected = endpoint
            break
    if not selected:
        return [
            "Native Chromium DevTools: a remote-debugging port was found, but its local endpoint did not answer /json/version.",
            "No browser state was changed and no other debugger was detached.",
        ]

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return [
            "Native Chromium DevTools endpoint is available, but Playwright's CDP client could not load: "
            + f"{type(exc).__name__}: {exc}",
        ]

    events = deque(maxlen=_MAX_EVENTS)
    pages_seen = 0
    snapshots = []
    started = time.monotonic()
    playwright = None
    try:
        playwright = sync_playwright().start()
        browser = playwright.chromium.connect_over_cdp(selected, timeout=5000)
        contexts = list(browser.contexts)
        pages = [page for context in contexts for page in context.pages]
        pages_seen = len(pages)

        def add(kind: str, **fields) -> None:
            safe = {}
            for key, value in fields.items():
                if key in {"url", "resource"}:
                    safe[key] = _safe_url(value)
                elif key in {"message", "error", "status_text"}:
                    safe[key] = _safe_diagnostic_text(value)[:700]
                else:
                    safe[key] = str(value)[:700]
            events.append({"kind": kind, **safe})

        for page in pages[:20]:
            page.on("console", lambda msg, p=page: add(
                "console", page=p.url, level=msg.type, message=msg.text
            ) if msg.type in {"error", "warning"} else None)
            page.on("pageerror", lambda error, p=page: add(
                "javascript_exception", page=p.url, message=str(error)
            ))
            page.on("requestfailed", lambda request, p=page: add(
                "request_failed", page=p.url, resource=request.url,
                error=request.failure or "request failed",
                method=request.method,
            ))
            page.on("response", lambda response, p=page: add(
                "http_error", page=p.url, resource=response.url,
                status=response.status, status_text=response.status_text,
            ) if response.status >= 400 else None)
            try:
                snapshot = _page_snapshot(page)
                snapshot["url"] = _safe_url(snapshot.get("url"))
                snapshots.append(snapshot)
            except Exception as exc:
                add("page_inspection_failed", page=page.url, error=exc)

        # Allow already-active requests and page errors to surface; do not reload.
        time.sleep(max(0.2, min(float(capture_seconds), 4.0)))
        lines = [
            "Native Chromium DevTools: CONNECTED to an existing browser process.",
            f"Endpoint: {selected}; browser={str((metadata or {}).get('Browser') or 'Chromium')[:100]}",
            f"Existing tabs inspected: {pages_seen}; no tab was navigated or reloaded.",
        ]
        for index, snapshot in enumerate(snapshots[:20], 1):
            lines.append(
                f"Tab {index}: title={str(snapshot.get('title') or '')[:120]!r}; "
                f"url={snapshot.get('url')}; ready={snapshot.get('ready_state')}; "
                f"DOM_bytes={snapshot.get('html_bytes')}; images={snapshot.get('images')} "
                f"(broken={len(snapshot.get('broken_images') or [])}); "
                f"forms={snapshot.get('forms')}; controls={snapshot.get('controls')} "
                f"(invisible={snapshot.get('invisible_controls')}); "
                f"resources={snapshot.get('resource_count')}; "
                f"completed_http_errors={len(snapshot.get('failed_resources') or [])}; "
                f"DOMContentLoaded={snapshot.get('dom_content_loaded_ms')}ms; "
                f"load={snapshot.get('load_complete_ms')}ms"
            )
            for image_url in (snapshot.get("broken_images") or [])[:8]:
                lines.append("  Broken image: " + str(image_url)[:300])
            for resource in (snapshot.get("failed_resources") or [])[:12]:
                lines.append(
                    f"  Completed resource HTTP error: status={resource.get('status')}; "
                    f"{resource.get('name')}; duration={resource.get('duration_ms')}ms"
                )
            for resource in (snapshot.get("slow_resources") or [])[:8]:
                lines.append(
                    f"  Slow resource: {resource.get('duration_ms')}ms; "
                    f"{resource.get('name')}; bytes={resource.get('transfer_bytes')}"
                )

        if events:
            lines.append(f"Console/network events captured during {time.monotonic()-started:.1f}s:")
            for event in list(events):
                details = " ".join(
                    f"{key}={value}" for key, value in event.items() if key != "kind"
                )
                lines.append(f"  {event['kind']}: {details}"[:1000])
        else:
            lines.append(
                f"No console warnings/errors, uncaught page exceptions, failed requests or HTTP 4xx/5xx responses "
                f"were observed during the {time.monotonic()-started:.1f}s capture window."
            )
        lines.extend(_diagnostic_hints(list(events), snapshots))
        lines.extend(_browser_recovery_plan(list(events), snapshots))
        lines.append(
            "Performance note: timings and slow resources are page-reported measurements, "
            "not a full CPU profiler or historical trace."
        )
        lines.append(
            "Connection policy: JERVIS used a separate read-only CDP client and did not issue "
            "Browser.close, detach another client's session, or modify browser settings."
        )
        return lines
    except Exception as exc:
        return [
            "Native Chromium DevTools attachment failed: "
            + f"{type(exc).__name__}: {exc}",
            "The browser was not restarted and no existing debugger was detached.",
        ]
    finally:
        if playwright is not None:
            try:
                playwright.stop()
            except Exception:
                pass
