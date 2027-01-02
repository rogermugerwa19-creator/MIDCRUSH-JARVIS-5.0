"""Read-only Supabase Management API connector.

Lists projects, inspects project metadata and lists database branches. It never
reads database rows, SQL contents, API keys, secrets, logs or billing data.
"""
from __future__ import annotations

import re
import urllib.parse

PLUGIN = {
    "name": "supabase",
    "description": (
        "Read-only Supabase Management API access. List accessible Supabase projects, "
        "inspect a project's basic metadata and list its database branches. It cannot "
        "create or delete projects, alter settings, read database contents, retrieve "
        "API keys or secrets, run SQL, or deploy functions."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {"type": "STRING", "enum": ["list_projects", "get_project", "list_branches"]},
            "project_ref": {"type": "STRING", "description": "Supabase project reference for project or branch inspection."},
            "query": {"type": "STRING", "description": "Optional project name or ref filter."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "supabase",
    "title": "Supabase account (read-only)",
    "fields": [
        {"key": "personal_access_token", "label": "Supabase scoped personal access token",
         "type": "password", "secure": True,
         "placeholder": "Use Projects read and Project settings read-only permissions"},
    ],
    "action": {"label": "CONNECT / TEST SUPABASE", "run": None},
}


def _token():
    from plugins._secure_store import load_secret
    token = load_secret("supabase_management_pat")
    if not token:
        raise RuntimeError("Supabase is not connected. Open Plugins Hub → Plugin Settings and connect it.")
    return token


def _request(path):
    import requests
    response = requests.get(
        "https://api.supabase.com" + path,
        headers={"Authorization": f"Bearer {_token()}", "Accept": "application/json"},
        timeout=(8, 20),
    )
    if response.status_code == 401:
        raise RuntimeError("Supabase rejected the personal access token. Reconnect it.")
    if response.status_code == 403:
        raise RuntimeError("Supabase denied this read. Check that the scoped token has the required read-only permission.")
    response.raise_for_status()
    return response.json()


def _connect(settings):
    token = str(settings.get("personal_access_token") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        token = token or load_secret("supabase_management_pat") or ""
        if not token:
            return False, "Enter a Supabase scoped personal access token."
        import requests
        response = requests.get(
            "https://api.supabase.com/v1/projects",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            timeout=(8, 15),
        )
        if response.status_code in (401, 403):
            return False, "Supabase rejected the token or its Projects read permission."
        response.raise_for_status()
        projects = response.json()
        save_secret("supabase_management_pat", token)
        count = len(projects) if isinstance(projects, list) else 0
        return True, f"Connected to Supabase. Read-only project access verified ({count} visible projects). Token encrypted with Windows DPAPI."
    except Exception as exc:
        return False, f"Supabase connection failed: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _project_ref(value):
    value = str(value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("Provide a valid Supabase project reference.")
    return urllib.parse.quote(value, safe="")


def _list_projects(query):
    rows = _request("/v1/projects")
    needle = str(query or "").strip().casefold()
    matches = [p for p in rows if not needle or needle in
               (str(p.get("name", "")) + " " + str(p.get("ref", "")) + " " +
                str(p.get("region", ""))).casefold()]
    if not matches:
        return "No matching Supabase projects were found."
    return "Supabase projects (up to 30):\n" + "\n".join(
        f"- {p.get('name')} | ref {p.get('ref')} | {p.get('region')} | "
        f"{p.get('status')} | created {p.get('created_at', 'unknown')}"
        for p in matches[:30]
    )


def _get_project(project_ref):
    data = _request("/v1/projects/" + _project_ref(project_ref))
    return (
        f"Supabase project: {data.get('name', 'unknown')}\n"
        f"Project ref: {data.get('ref', project_ref)}\n"
        f"Region: {data.get('region', 'unknown')}\n"
        f"Status: {data.get('status', 'unknown')}\n"
        f"Created: {data.get('created_at', 'unknown')}\n"
        f"Organization: {data.get('organization_id', 'not reported')}\n"
        "Only project metadata was read; no database contents or secrets were accessed."
    )


def _list_branches(project_ref):
    rows = _request("/v1/projects/" + _project_ref(project_ref) + "/branches")
    if not rows:
        return f"No database branches were returned for Supabase project {project_ref}."
    return f"Supabase database branches for {project_ref}:\n" + "\n".join(
        f"- {b.get('name')} | status {b.get('status', 'unknown')} | "
        f"default {bool(b.get('is_default'))} | git branch {b.get('git_branch') or 'not linked'}"
        for b in rows[:30]
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    try:
        if operation == "list_projects":
            return _list_projects(parameters.get("query"))
        if operation == "get_project":
            return _get_project(parameters.get("project_ref"))
        if operation == "list_branches":
            return _list_branches(parameters.get("project_ref"))
        return "Unknown Supabase operation."
    except Exception as exc:
        return f"Supabase could not complete {operation}: {exc}"
