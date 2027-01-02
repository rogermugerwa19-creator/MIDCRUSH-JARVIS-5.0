"""Read-only Supabase Data API integration for JERVIS.

Only publishable / legacy anon keys are accepted. Secret and service_role keys
are rejected because they bypass Row Level Security and must stay server-side.
"""
from __future__ import annotations

import base64
import json
import re
from urllib.parse import urlsplit

import httpx

from core import outcome

_NAMESPACE = "supabase_control"
_SECRET_NAME = "plugin:supabase_control:api_key"
_TABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_COLUMNS_RE = re.compile(r"^\*$|^[A-Za-z_][A-Za-z0-9_]*(?:,[A-Za-z_][A-Za-z0-9_]*)*$")


def _settings(overrides: dict | None = None) -> dict:
    from memory.config_manager import get_plugin_config

    values = get_plugin_config(_NAMESPACE)
    if isinstance(overrides, dict):
        values.update({k: v for k, v in overrides.items() if v not in (None, "")})
    return values


def _key_role(key: str) -> str:
    """Inspect legacy JWT key role without trusting an undecodable token."""
    parts = str(key or "").split(".")
    if len(parts) != 3:
        return ""
    try:
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
        data = json.loads(decoded.decode("utf-8"))
        return str(data.get("role") or "").lower()
    except Exception:
        return ""


def _credentials(settings: dict | None = None) -> tuple[str, str]:
    from core import secretstore

    cfg = _settings(settings)
    project_url = str(cfg.get("project_url") or "").strip().rstrip("/")
    stored_key = str(cfg.get("api_key") or "")
    api_key = (
        secretstore.reveal(stored_key, _SECRET_NAME)
        if secretstore.is_protected(stored_key) else stored_key
    )
    return project_url, api_key.strip()


def _validate(project_url: str, api_key: str) -> str:
    if not project_url or not api_key:
        return (
            "Set the Supabase Project URL and publishable key in "
            "PLUGINS → Supabase settings."
        )
    parsed = urlsplit(project_url)
    if not parsed.hostname or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return "Project URL must be the origin only, for example https://your-project.supabase.co."
    if parsed.scheme != "https" and parsed.hostname not in ("localhost", "127.0.0.1"):
        return "Supabase Project URL must use HTTPS."
    if api_key.startswith("sb_secret_") or _key_role(api_key) == "service_role":
        return (
            "This is a Supabase secret/service_role key. JERVIS deliberately refuses "
            "it because it bypasses Row Level Security. Use a publishable key "
            "(sb_publishable_...) or a legacy anon key instead."
        )
    if not api_key.startswith("sb_publishable_") and not api_key.startswith("eyJ"):
        return (
            "Use a Supabase publishable key (sb_publishable_...) or a legacy anon JWT key."
        )
    return ""


def _headers(api_key: str) -> dict:
    return {
        "apikey": api_key,
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "User-Agent": "MIDCRUSH-JERVIS",
    }


def _request(project_url: str, api_key: str, path: str,
             params: dict | None = None) -> tuple[object | None, str]:
    error = _validate(project_url, api_key)
    if error:
        return None, error
    try:
        response = httpx.get(
            project_url + path,
            params=params or {},
            headers=_headers(api_key),
            timeout=18.0,
            follow_redirects=True,
        )
        if response.status_code in (401, 403):
            return None, (
                "Supabase denied this request. Check the publishable key, Data API "
                "settings, table grants, and Row Level Security policies."
            )
        if response.status_code == 404:
            return None, (
                "Supabase returned 404. Check the Project URL, Data API availability, "
                "and whether the requested table is exposed."
            )
        response.raise_for_status()
        return response.json(), ""
    except httpx.TimeoutException:
        return None, "Supabase request timed out."
    except httpx.HTTPStatusError as exc:
        return None, f"Supabase returned HTTP {exc.response.status_code}."
    except (httpx.HTTPError, ValueError) as exc:
        return None, f"Supabase request failed: {type(exc).__name__}: {exc}"


def check_connection(settings: dict | None = None) -> tuple[bool, str]:
    project_url, api_key = _credentials(settings)
    # PostgREST's OpenAPI root requires an elevated key on current Supabase.
    # Use the public Auth settings endpoint as a safe connectivity check instead.
    data, error = _request(project_url, api_key, "/auth/v1/settings")
    if error:
        return False, error
    providers = data.get("external", {}) if isinstance(data, dict) else {}
    enabled = sorted(
        str(name) for name, active in providers.items() if active
    ) if isinstance(providers, dict) else []
    suffix = (
        f" Enabled external sign-in providers: {', '.join(enabled[:8])}."
        if enabled else ""
    )
    return True, (
        "Connected to the Supabase Auth endpoint. Database access has not been "
        "tested yet; query an explicitly named table to check its grants and RLS."
        + suffix
    )


def _select(project_url: str, api_key: str, table: str,
            columns: str = "*", limit: int = 10) -> str:
    table = str(table or "").strip()
    columns = str(columns or "*").strip()
    if not _TABLE_RE.fullmatch(table):
        return outcome.failed(
            "supabase_control", "table must be a simple table/view name"
        )
    if not _COLUMNS_RE.fullmatch(columns):
        return outcome.failed(
            "supabase_control",
            "columns must be * or a comma-separated list of simple column names",
        )
    count = max(1, min(20, int(limit or 10)))
    data, error = _request(
        project_url,
        api_key,
        f"/rest/v1/{table}",
        params={"select": columns, "limit": count},
    )
    if error:
        return outcome.failed(
            "supabase_control", error, table=table
        )
    if not isinstance(data, list):
        return outcome.failed(
            "supabase_control",
            "Supabase returned an unexpected table response",
            table=table,
        )
    preview = json.dumps(data, ensure_ascii=False, indent=2, default=str)[:12000]
    if not data:
        return f"Supabase returned no visible rows from {table!r} (or RLS hid them)."
    return outcome.untrusted(
        "supabase-query",
        f"Table: {table}\nRows returned: {len(data)} (limit {count})\n\n{preview}",
    )


PLUGIN = {
    "name": "supabase_control",
    "description": (
        "Read-only Supabase integration. Check the public Auth endpoint and "
        "select a small preview from an explicitly named table. Uses publishable "
        "or legacy anon keys only. It refuses secret/service_role keys and never "
        "uses the elevated OpenAPI schema endpoint or writes, updates, or deletes "
        "database rows. Table access is restricted by Postgres grants and Row "
        "Level Security."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "status | select"
            },
            "table": {
                "type": "STRING",
                "description": "Simple table or view name for select"
            },
            "columns": {
                "type": "STRING",
                "description": "Optional * or comma-separated simple column names"
            },
            "limit": {
                "type": "INTEGER",
                "description": "Maximum rows to return, 1 to 20"
            }
        },
        "required": ["action"]
    }
}


PLUGIN_SETTINGS = {
    "namespace": _NAMESPACE,
    "title": "SUPABASE",
    "fields": [
        {
            "key": "project_url",
            "type": "text",
            "label": "Supabase Project URL",
            "placeholder": "https://your-project.supabase.co"
        },
        {
            "key": "api_key",
            "type": "secret",
            "label": "Publishable key (or legacy anon key)",
            "placeholder": "sb_publishable_... — never enter a secret/service_role key"
        }
    ],
    "action": {
        "label": "TEST SUPABASE CONNECTION",
        "run": check_connection
    }
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action") or "status").strip().lower()
    try:
        project_url, api_key = _credentials()
        error = _validate(project_url, api_key)
        if error:
            return outcome.failed("supabase_control", error)
        if action == "status":
            ok, message = check_connection()
            return (
                outcome.done("supabase_control", result="connected", detail=message)
                if ok else outcome.failed("supabase_control", message)
            )
        if action == "select":
            return _select(
                project_url, api_key,
                params.get("table", ""),
                columns=params.get("columns", "*"),
                limit=params.get("limit", 10),
            )
        return outcome.failed(
            "supabase_control", f"unsupported action {action!r}; use status or select"
        )
    except Exception as exc:
        return outcome.failed(
            "supabase_control",
            f"Supabase operation failed: {type(exc).__name__}: {exc}",
        )
