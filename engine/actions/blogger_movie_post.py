"""Independent-cursor Blogger movie-post workflow using an existing Chromium CDP session.

This tool never drives the physical mouse or keyboard and never launches Chrome.
It requires an already-running Chromium browser that exposes a loopback DevTools
endpoint. If that capability is absent, it stops rather than stealing the user's
cursor or opening another profile.
"""
from __future__ import annotations

import re
import time
import urllib.error
import urllib.request
from typing import Any

from core import outcome

# Primary movie blog configured for this user's Blogger workflow.
_DEFAULT_BLOG_URL = "https://www.blogger.com/blog/posts/1587249104798621450"


def _active_source_page(browser):
    pages = [p for context in browser.contexts for p in context.pages if not p.is_closed()]
    if not pages:
        raise RuntimeError("The connected browser has no open tabs.")
    for page in reversed(pages):
        try:
            if page.evaluate("document.visibilityState") == "visible":
                return page
        except Exception:
            continue
    return pages[-1]


def _source_movie_title(page) -> str:
    try:
        data = page.evaluate("""() => ({
          title: document.title || '',
          h1: [...document.querySelectorAll('h1')]
            .map(e => (e.innerText || '').trim()).find(Boolean) || '',
          og: document.querySelector('meta[property="og:title"]')?.content || ''
        })""")
    except Exception:
        data = {}
    candidate = str(data.get("h1") or data.get("og") or data.get("title") or "").strip()
    # Remove common site suffixes without guessing the movie name.
    candidate = re.split(r"\s+[|–—-]\s+", candidate, maxsplit=1)[0].strip()
    return candidate[:180]


def _valid_image_url(url: str) -> bool:
    value = str(url or "").strip()
    if not value.lower().startswith(("https://", "http://")):
        return False
    request = urllib.request.Request(
        value, headers={"User-Agent": "Mozilla/5.0 JERVIS image-check"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=7) as response:
            content_type = str(response.headers.get("Content-Type") or "").lower()
            sample = response.read(32)
            return response.status == 200 and (
                content_type.startswith("image/")
                or sample.startswith((b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF"))
            )
    except (OSError, ValueError, urllib.error.URLError):
        return False


def _find_image(movie_title: str) -> dict[str, str]:
    from actions.web_search import image_results

    queries = [
        f"{movie_title} official movie poster",
        f"{movie_title} film poster",
    ]
    seen = set()
    for query in queries:
        try:
            rows = image_results(query, max_results=12)
        except Exception:
            rows = []
        for row in rows:
            direct = str(row.get("image") or "").strip()
            if not direct or direct in seen:
                continue
            seen.add(direct)
            if _valid_image_url(direct):
                return {
                    "title": str(row.get("title") or "Movie artwork")[:180],
                    "image_url": direct,
                    "source_page": str(row.get("url") or "")[:1000],
                    "publisher": str(row.get("source") or "")[:180],
                    "query": query,
                }
    raise RuntimeError(
        "Image search returned no directly reachable image file. "
        "No search-results page URL was inserted as an image."
    )


def _click_first(page, selectors: list[str], text_names: list[str], timeout: int = 3500) -> bool:
    for selector in selectors:
        try:
            loc = page.locator(selector).first
            if loc.count() and loc.is_visible():
                loc.click(timeout=timeout)
                return True
        except Exception:
            pass
    for name in text_names:
        try:
            loc = page.get_by_role("button", name=re.compile(name, re.I)).first
            if loc.count() and loc.is_visible():
                loc.click(timeout=timeout)
                return True
        except Exception:
            pass
        try:
            loc = page.get_by_text(re.compile(name, re.I)).first
            if loc.count() and loc.is_visible():
                loc.click(timeout=timeout)
                return True
        except Exception:
            pass
    return False


def _fill_first(page, selectors: list[str], value: str, timeout: int = 4000) -> bool:
    for selector in selectors:
        try:
            loc = page.locator(selector).first
            if loc.count() and loc.is_visible():
                loc.fill(value, timeout=timeout)
                return True
        except Exception:
            pass
    return False


def _editor_body_locator(page):
    candidates = [
        'div[contenteditable="true"][aria-label*="Post body" i]',
        'div[contenteditable="true"][aria-label*="body" i]',
        'div[contenteditable="true"].editable',
        'div[contenteditable="true"]',
    ]
    for selector in candidates:
        try:
            loc = page.locator(selector).first
            if loc.count() and loc.is_visible():
                return loc
        except Exception:
            pass
    # Some Blogger builds host the editable surface in an iframe.
    for frame in page.frames:
        try:
            loc = frame.locator('body[contenteditable="true"], div[contenteditable="true"]').first
            if loc.count() and loc.is_visible():
                return loc
        except Exception:
            pass
    return None


def _insert_image_by_url(page, image_url: str) -> bool:
    opened = _click_first(
        page,
        [
            'button[aria-label*="Insert image" i]',
            '[role="button"][aria-label*="Insert image" i]',
            'button[title*="Insert image" i]',
        ],
        ["Insert image"],
    )
    if not opened:
        return False
    time.sleep(0.25)
    if not _click_first(page, [], ["By URL", "From URL"]):
        return False
    time.sleep(0.25)
    if not _fill_first(
        page,
        [
            'input[placeholder*="URL" i]',
            'input[aria-label*="URL" i]',
            '[role="dialog"] input[type="text"]',
            'input[type="url"]',
        ],
        image_url,
    ):
        return False
    if not _click_first(
        page,
        ['[role="dialog"] button:has-text("Select")',
         '[role="dialog"] button:has-text("Insert")'],
        ["Select", "Insert"],
    ):
        return False
    time.sleep(0.7)
    return True


def _create_draft(browser, title: str, description: str, image: dict[str, str],
                  blog_url: str = "") -> dict[str, Any]:
    context = browser.contexts[0] if browser.contexts else browser.new_context()
    page = context.new_page()  # independent tab; does not move the physical pointer
    try:
        page.goto(blog_url or _DEFAULT_BLOG_URL, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(900)
        if "accounts.google.com" in page.url:
            raise RuntimeError("Blogger requires sign-in in this browser profile.")
        if not _click_first(
            page,
            ['a[aria-label*="New post" i]', 'button[aria-label*="New post" i]'],
            ["New post", "Create new post"],
            timeout=6000,
        ):
            raise RuntimeError(
                "Blogger opened, but its New post control was not found. "
                "No draft was created."
            )
        page.wait_for_timeout(900)
        if not _fill_first(
            page,
            [
                'textarea[aria-label="Title"]',
                'input[aria-label="Title"]',
                'textarea[placeholder*="Title" i]',
                'input[placeholder*="Title" i]',
            ],
            title,
        ):
            raise RuntimeError("The Blogger post title field was not found.")
        body = _editor_body_locator(page)
        if body is None:
            raise RuntimeError("The Blogger post body editor was not found.")
        body.fill(description, timeout=5000)
        image_inserted = _insert_image_by_url(page, image["image_url"])
        if not image_inserted:
            raise RuntimeError(
                "The description was entered, but Blogger's Insert image → By URL "
                "controls could not be completed. The draft was left unpublished; "
                "the image was not claimed as inserted."
            )
        # Verify the image exists in the post editor, not merely in the dialog.
        image_present = False
        for frame in page.frames:
            try:
                image_present = bool(frame.locator("img").evaluate_all(
                    "(nodes, expected) => nodes.some(node => "
                    "node.src === expected || node.currentSrc === expected)",
                    image["image_url"],
                ))
                if image_present:
                    break
            except Exception:
                continue
        if not image_present:
            raise RuntimeError(
                "Blogger accepted the image dialog, but the editor did not expose "
                "the inserted image for verification. Draft remains unpublished."
            )
        # Blogger autosaves. Click its explicit Save control when available.
        _click_first(page, ['button[aria-label*="Save" i]'], ["Save"], timeout=2500)
        page.wait_for_timeout(900)
        return {
            "status": "draft_prepared",
            "title": title,
            "blogger_url": page.url,
            "image_url": image["image_url"],
            "image_source_page": image["source_page"],
            "description_characters": len(description),
            "image_verified": True,
            "published": False,
        }
    except Exception:
        # Keep the editor tab open when a partial draft exists so the user can
        # inspect it; close only a blank/login tab with no post editor.
        raise


def blogger_movie_post(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action") or "prepare").strip().lower()
    movie_title = str(params.get("movie_title") or "").strip()

    # Research and image discovery do not require control of the user's browser.
    # This lets an explicit request such as "make a Moana post" proceed even
    # when Chrome has no DevTools endpoint. Browser access is required only to
    # infer an omitted title from the active page or to edit Blogger.
    if action in {"prepare", "research", "find_image"}:
        if not movie_title:
            try:
                from actions.browser_debugger import _devtools_endpoints, _probe
                endpoint = next((ep for ep in _devtools_endpoints() if _probe(ep)), "")
                if not endpoint:
                    return outcome.failed(
                        "blogger_movie_post",
                        "The movie title was not supplied and the active Chrome page "
                        "cannot be inspected because this session has no DevTools "
                        "connection. Supply the movie title and JERVIS can still "
                        "research the film and find its poster.",
                    )
                from playwright.sync_api import sync_playwright
                with sync_playwright() as playwright:
                    browser = playwright.chromium.connect_over_cdp(endpoint, timeout=5000)
                    movie_title = _source_movie_title(_active_source_page(browser))
            except Exception as exc:
                return outcome.failed("blogger_movie_post", f"Could not read the active page: {type(exc).__name__}: {exc}")
        if not movie_title:
            return outcome.failed(
                "blogger_movie_post",
                "The current website did not expose a reliable movie title. Supply the movie title; JERVIS will not guess.",
            )
        try:
            image = _find_image(movie_title)
        except Exception as exc:
            return outcome.failed("blogger_movie_post", f"Poster search failed: {type(exc).__name__}: {exc}")
        try:
            from actions.web_search import _research
            research = _research(
                f"factual plot synopsis for the film {movie_title}; "
                "use reliable sources and identify the original release year"
            )
        except Exception as exc:
            research = f"Synopsis research unavailable: {type(exc).__name__}: {exc}"
        return outcome.done(
            "blogger_movie_post",
            movie_title=movie_title,
            image_title=image["title"],
            direct_image_url=image["image_url"],
            image_source_page=image["source_page"],
            image_publisher=image["publisher"],
            synopsis_research=str(research)[:7000],
            next_step="Write an original concise description from the research, then call action=create_draft with movie_title, description and the selected direct image_url. Do not stop after research.",
        )

    if action == "create_draft":
        description = str(params.get("description") or "").strip()
        if len(description) < 80:
            return outcome.failed(
                "blogger_movie_post",
                "A researched original movie description of at least 80 characters is required. "
                "Prepare/research the movie first; do not invent plot details.",
            )
        try:
            from actions.browser_debugger import _devtools_endpoints, _probe
            endpoint = next((ep for ep in _devtools_endpoints() if _probe(ep)), "")
            if not endpoint:
                image_url = str(params.get("image_url") or "").strip()
                return outcome.failed(
                    "blogger_movie_post",
                    "Blogger insertion is blocked because the existing Chrome session "
                    "does not expose a DevTools connection. The draft was NOT created. "
                    "Give the user the researched poster URL and description below so "
                    "the work already completed is not lost; clearly label them as not inserted.",
                    movie_title=movie_title or str(params.get("movie_title") or "").strip(),
                    poster_url=image_url or None,
                    poster_source_page=str(params.get("image_source_page") or "") or None,
                    description=description,
                    inserted=False,
                    draft_created=False,
                )
            from playwright.sync_api import sync_playwright
            with sync_playwright() as playwright:
                browser = playwright.chromium.connect_over_cdp(endpoint, timeout=5000)
                title = movie_title or str(params.get("movie_title") or "").strip()
                if not title:
                    return outcome.failed("blogger_movie_post", "movie_title is required for create_draft.")
                image_url = str(params.get("image_url") or "").strip()
                if image_url:
                    if not _valid_image_url(image_url):
                        return outcome.failed(
                            "blogger_movie_post",
                            "The supplied image URL did not return a directly reachable image file.",
                        )
                    image = {
                        "image_url": image_url,
                        "source_page": str(params.get("image_source_page") or ""),
                        "title": "Selected movie artwork",
                    }
                else:
                    image = _find_image(title)
                result = _create_draft(
                    browser,
                    title,
                    description,
                    image,
                    blog_url=str(params.get("blog_url") or "").strip(),
                )
                return outcome.done("blogger_movie_post", **result)
        except Exception as exc:
            return outcome.failed("blogger_movie_post", f"{type(exc).__name__}: {exc}")

    return outcome.failed("blogger_movie_post", "action must be prepare or create_draft")


TOOL = {
    "name": "blogger_movie_post",
    "description": (
        "Researches movie artwork and synopsis independently of browser access, then "
        "creates an unpublished Blogger movie-post draft using an independent "
        "Playwright/CDP browser tab in the user's existing signed-in Chromium session. "
        "It never uses the physical mouse/keyboard and never launches Chrome. "
        "First call action='prepare' to inspect the currently active website, infer "
        "the movie title from its page heading/title when not supplied, search image "
        "results, validate a direct image-file URL, and gather synopsis research. "
        "Then write an original accurate description and call action='create_draft' "
        "with movie_title and description; it inserts the selected direct image URL "
        "through Blogger's Insert image → By URL flow and verifies the image in the "
        "editor. It saves/prepares an unpublished draft only; it NEVER publishes. "
        "Browser access is required only for active-page title inference and Blogger insertion. "
        "If the current Chromium session has no already-exposed loopback DevTools "
        "endpoint, it reports that insertion is blocked without moving the user's cursor "
        "or launching another profile. "
        "Never treat a source-page/search-result URL as an image URL."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "prepare | create_draft"},
            "movie_title": {"type": "STRING", "description": "Optional movie title; otherwise inferred from the current website's active page heading/title."},
            "description": {"type": "STRING", "description": "Original researched movie description, required for create_draft."},
            "image_url": {"type": "STRING", "description": "Optional directly reachable image-file URL returned by prepare."},
            "image_source_page": {"type": "STRING", "description": "Source page URL for selected artwork, kept separate from the direct image URL."},
            "blog_url": {"type": "STRING", "description": "Optional exact Blogger dashboard or blog URL; otherwise opens Blogger dashboard in a new tab."},
        },
        "required": ["action"],
    },
    "handler": blogger_movie_post,
}
