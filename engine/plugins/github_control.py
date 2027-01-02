"""Read-only GitHub integration for JERVIS."""
from __future__ import annotations

import base64
import json
import re
from urllib.parse import quote

import httpx

from core import outcome

_NAMESPACE = "github_control"
_SECRET_NAME = "plugin:github_control:token"
_API = "https://api.github.com"
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _settings(overrides: dict | None = None) -> dict:
    from memory.config_manager import get_plugin_config

    values = get_plugin_config(_NAMESPACE)
    if isinstance(overrides, dict):
        values.update({k: v for k, v in overrides.items() if v not in (None, "")})
    return values


def _token(settings: dict | None = None) -> str:
    from core import secretstore

    value = str(_settings(settings).get("token") or "")
    if not value:
        return ""
    if secretstore.is_protected(value):
        return secretstore.reveal(value, _SECRET_NAME)
    return value


def _headers(settings: dict | None = None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "MIDCRUSH-JERVIS",
    }
    token = _token(settings)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _request(path: str, *, params: dict | None = None,
             settings: dict | None = None) -> tuple[dict | list | None, str]:
    try:
        response = httpx.get(
            f"{_API}{path}",
            params=params or {},
            headers=_headers(settings),
            timeout=18.0,
            follow_redirects=True,
        )
        if response.status_code == 401:
            return None, (
                "GitHub rejected the token. Check the token in PLUGINS → GitHub "
                "settings, or leave the token empty for public repositories."
            )
        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining")
            if remaining == "0":
                return None, "GitHub API rate limit reached; retry after its reset time."
            return None, "GitHub denied this request. Check repository permissions and token access."
        if response.status_code == 404:
            return None, (
                "GitHub returned 404. The repository or file may not exist, or the "
                "token may not have access to a private repository."
            )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, (dict, list)):
            return None, "GitHub returned an unexpected response format."
        return data, ""
    except httpx.TimeoutException:
        return None, "GitHub API request timed out."
    except httpx.HTTPStatusError as exc:
        return None, f"GitHub API returned HTTP {exc.response.status_code}."
    except (httpx.HTTPError, ValueError) as exc:
        return None, f"GitHub API request failed: {type(exc).__name__}: {exc}"


def check_connection(settings: dict | None = None) -> tuple[bool, str]:
    token = _token(settings)
    if not token:
        return False, (
            "No GitHub token is saved. Add a fine-grained token in PLUGINS → "
            "GitHub settings. Public repository search can work without one."
        )
    data, error = _request("/user", settings=settings)
    if error:
        return False, error
    login = str(data.get("login") or "GitHub user")
    return True, f"Connected to GitHub as {login}. Read-only repository access is enabled."


def _repository(full_name: str, settings: dict | None = None) -> str:
    full_name = str(full_name or "").strip()
    if not _REPO_RE.fullmatch(full_name):
        return outcome.failed(
            "github_control", "repository must use owner/repository format"
        )
    data, error = _request(
        f"/repos/{quote(full_name, safe='/')}", settings=settings
    )
    if error:
        return outcome.failed("github_control", error, repository=full_name)
    fields = (
        f"Repository: {data.get('full_name', full_name)}\n"
        f"Description: {data.get('description') or '(none)'}\n"
        f"Visibility: {data.get('visibility') or ('private' if data.get('private') else 'public')}\n"
        f"Default branch: {data.get('default_branch') or 'unknown'}\n"
        f"Language: {data.get('language') or 'unknown'}\n"
        f"Stars: {data.get('stargazers_count', 0)}\n"
        f"Forks: {data.get('forks_count', 0)}\n"
        f"Open issues: {data.get('open_issues_count', 0)}\n"
        f"URL: {data.get('html_url') or ''}"
    )
    return outcome.untrusted("github-repository", fields)


def _search(query: str, max_results: int = 8,
            settings: dict | None = None) -> str:
    query = str(query or "").strip()
    if not query:
        return outcome.failed("github_control", "a repository search query is required")
    count = max(1, min(15, int(max_results or 8)))
    data, error = _request(
        "/search/repositories",
        params={"q": query, "per_page": count, "sort": "updated"},
        settings=settings,
    )
    if error:
        return outcome.failed("github_control", error, query=query)
    items = data.get("items") or []
    if not items:
        return "GitHub found no repositories matching that search."
    lines = []
    for item in items:
        lines.append(
            f"{item.get('full_name', '')}\n"
            f"Description: {str(item.get('description') or '(none)')[:240]}\n"
            f"Language: {item.get('language') or 'unknown'}\n"
            f"Stars: {item.get('stargazers_count', 0)}\n"
            f"Updated: {item.get('updated_at') or 'unknown'}\n"
            f"URL: {item.get('html_url') or ''}"
        )
    return outcome.untrusted("github-search-results", "\n\n".join(lines))


def _issues(full_name: str, state: str = "open", max_results: int = 8,
            settings: dict | None = None) -> str:
    full_name = str(full_name or "").strip()
    if not _REPO_RE.fullmatch(full_name):
        return outcome.failed(
            "github_control", "repository must use owner/repository format"
        )
    state = str(state or "open").lower().strip()
    if state not in ("open", "closed", "all"):
        return outcome.failed("github_control", "issue state must be open, closed, or all")
    count = max(1, min(20, int(max_results or 8)))
    data, error = _request(
        f"/repos/{quote(full_name, safe='/')}/issues",
        params={"state": state, "per_page": count, "sort": "updated"},
        settings=settings,
    )
    if error:
        return outcome.failed("github_control", error, repository=full_name)
    if not data:
        return f"No {state} issues or pull requests were found in {full_name}."
    lines = []
    for item in data:
        kind = "Pull request" if item.get("pull_request") else "Issue"
        labels = ", ".join(
            str(label.get("name") or "") for label in (item.get("labels") or [])
        )
        lines.append(
            f"{kind} #{item.get('number')}: {item.get('title') or '(untitled)'}\n"
            f"State: {item.get('state') or state}\n"
            f"Author: {(item.get('user') or {}).get('login') or 'unknown'}\n"
            f"Labels: {labels or '(none)'}\n"
            f"Updated: {item.get('updated_at') or 'unknown'}\n"
            f"URL: {item.get('html_url') or ''}"
        )
    return outcome.untrusted("github-issues", "\n\n".join(lines))


def _read_file(full_name: str, path: str, ref: str = "",
               settings: dict | None = None) -> str:
    full_name = str(full_name or "").strip()
    path = str(path or "").strip().strip("/")
    if not _REPO_RE.fullmatch(full_name) or not path or "\x00" in path:
        return outcome.failed(
            "github_control", "provide a valid owner/repository and file path"
        )
    url_path = quote(path, safe="/")
    params = {"ref": str(ref).strip()} if str(ref or "").strip() else {}
    data, error = _request(
        f"/repos/{quote(full_name, safe='/')}/contents/{url_path}",
        params=params, settings=settings,
    )
    if error:
        return outcome.failed(
            "github_control", error, repository=full_name, path=path
        )
    if data.get("type") != "file":
        return outcome.failed(
            "github_control", "the requested path is not a single file",
            repository=full_name, path=path,
        )
    if data.get("encoding") != "base64":
        return outcome.failed(
            "github_control", "GitHub did not return a base64 text file",
            repository=full_name, path=path,
        )
    try:
        raw = base64.b64decode(data.get("content") or "", validate=False)
        text = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        return outcome.failed(
            "github_control", f"could not decode file: {type(exc).__name__}: {exc}",
            repository=full_name, path=path,
        )
    truncated = len(text) > 14000
    text = text[:14000]
    header = f"File: {full_name}/{path}\nRef: {ref or 'default branch'}\n\n"
    if truncated:
        header += "[File preview truncated to 14,000 characters.]\n\n"
    return outcome.untrusted("github-file", header + text)


PLUGIN = {
    "name": "github_control",
    "description": (
        "Read-only GitHub integration. Search repositories, inspect repository "
        "metadata, list issues and pull requests, and read repository files. "
        "Use fine-grained tokens with only Metadata, Contents, and Issues "
        "read permissions for selected repositories. This plugin cannot push "
        "commits, modify files, create issues, or change repository settings."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "status | search | repository | issues | read_file"
            },
            "query": {
                "type": "STRING",
                "description": "Repository search text, for example MIDCRUSH-JARVIS"
            },
            "repository": {
                "type": "STRING",
                "description": "Repository in owner/repository format"
            },
            "path": {
                "type": "STRING",
                "description": "Repository file path for read_file"
            },
            "ref": {
                "type": "STRING",
                "description": "Optional branch, tag, or commit for read_file"
            },
            "state": {
                "type": "STRING",
                "description": "Issue state: open, closed, or all"
            },
            "max_results": {
                "type": "INTEGER",
                "description": "Maximum result count, 1 to 20"
            }
        },
        "required": ["action"]
    }
}


PLUGIN_SETTINGS = {
    "namespace": _NAMESPACE,
    "title": "GITHUB",
    "fields": [
        {
            "key": "token",
            "type": "secret",
            "label": "Fine-grained GitHub token (optional for public repos)",
            "placeholder": "Paste a read-only token; leave blank to keep a saved token"
        }
    ],
    "action": {
        "label": "TEST GITHUB CONNECTION",
        "run": check_connection
    }
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action") or "status").strip().lower()
    try:
        if action == "status":
            ok, message = check_connection()
            return (
                outcome.done("github_control", result="connected", detail=message)
                if ok else outcome.failed("github_control", message)
            )
        if action == "search":
            return _search(params.get("query", ""), params.get("max_results", 8))
        if action == "repository":
            return _repository(params.get("repository", ""))
        if action == "issues":
            return _issues(
                params.get("repository", ""),
                state=params.get("state", "open"),
                max_results=params.get("max_results", 8),
            )
        if action == "read_file":
            return _read_file(
                params.get("repository", ""),
                params.get("path", ""),
                ref=params.get("ref", ""),
            )
        return outcome.failed(
            "github_control",
            f"unsupported action {action!r}; use status, search, repository, issues, or read_file",
        )
    except Exception as exc:
        return outcome.failed(
            "github_control",
            f"GitHub operation failed: {type(exc).__name__}: {exc}",
        )
