"""Read-only Jira Cloud connector for project and issue inspection.

Uses an Atlassian account email and API token protected by Windows DPAPI.
All Jira operations are read-only; this plugin cannot create, edit, transition,
comment on, assign, or delete Jira issues.
"""
from __future__ import annotations

import re
import urllib.parse

PLUGIN = {
    "name": "jira",
    "description": (
        "Read-only Jira Cloud integration. List accessible projects, search issues "
        "by text or JQL, inspect issue details, status, priority, assignee, reporter, "
        "labels and description. Use when the user asks about Jira projects, tickets, "
        "bugs, tasks or sprint work. No issue creation, edits, transitions, comments, "
        "assignments or deletion."
    ),
    "tier": "extra",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {"type": "STRING", "enum": ["list_projects", "search_issues", "get_issue"]},
            "query": {"type": "STRING", "description": "Text to search for, or a Jira JQL query."},
            "issue_key": {"type": "STRING", "description": "Issue key such as DEMO-123."},
            "project_key": {"type": "STRING", "description": "Optional project key to limit issue search."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "jira",
    "title": "Jira Cloud account (read-only)",
    "fields": [
        {"key": "site_url", "label": "Jira Cloud site URL", "type": "text",
         "placeholder": "https://your-domain.atlassian.net"},
        {"key": "account_email", "label": "Atlassian account email", "type": "text",
         "placeholder": "name@example.com"},
        {"key": "api_token", "label": "Atlassian API token", "type": "password",
         "secure": True, "placeholder": "Encrypted with Windows DPAPI"},
    ],
    "action": {"label": "CONNECT / TEST JIRA", "run": None},
}


def _site(value: str) -> str:
    from urllib.parse import urlsplit
    raw = str(value or "").strip().rstrip("/")
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").lower()
    if (parsed.scheme != "https" or not host.endswith(".atlassian.net")
            or parsed.username or parsed.password or parsed.port
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
        raise ValueError("Use your HTTPS Jira Cloud site URL, such as https://example.atlassian.net.")
    return "https://" + host


def _credentials():
    from plugins._secure_store import load_secret
    return (
        load_secret("jira_site_url") or "",
        load_secret("jira_account_email") or "",
        load_secret("jira_api_token") or "",
    )


def _connect(settings: dict):
    try:
        from plugins._secure_store import load_secret, save_secret
        site = _site(settings.get("site_url") or load_secret("jira_site_url") or "")
        email = str(settings.get("account_email") or load_secret("jira_account_email") or "").strip()
        token = str(settings.get("api_token") or load_secret("jira_api_token") or "").strip()
        if not email or not token:
            return False, "Enter the Atlassian account email and API token."
        import requests
        response = requests.get(
            site + "/rest/api/3/myself",
            auth=(email, token),
            headers={"Accept": "application/json"},
            timeout=(8, 15),
        )
        if response.status_code in (401, 403):
            return False, "Jira rejected the email/token or the account lacks access."
        response.raise_for_status()
        account = response.json()
        display = account.get("displayName") or account.get("emailAddress") or email
        # Save only after the remote account has been verified.
        save_secret("jira_site_url", site)
        save_secret("jira_account_email", email)
        save_secret("jira_api_token", token)
        return True, f"Connected to {site} as {display}. Jira access verified; connector is read-only."
    except Exception as exc:
        return False, f"Jira connection failed: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _request(path: str, params=None):
    import requests
    site, email, token = _credentials()
    if not site or not email or not token:
        raise RuntimeError("Jira is not connected. Open Plugins Hub → Plugin Settings and connect Jira.")
    response = requests.get(
        site + path,
        params=params or {},
        auth=(email, token),
        headers={"Accept": "application/json"},
        timeout=(8, 20),
    )
    if response.status_code in (401, 403):
        raise RuntimeError("Jira denied access. Reconnect and check the account's project permissions.")
    if response.status_code == 429:
        raise RuntimeError("Jira rate limit reached. Wait briefly before retrying.")
    response.raise_for_status()
    return response.json()


def _plain(value, limit=500):
    if isinstance(value, str):
        return value[:limit]
    if isinstance(value, dict):
        parts = []
        if value.get("text"):
            parts.append(str(value["text"]))
        for child in value.get("content", [])[:30]:
            rendered = _plain(child, limit)
            if rendered:
                parts.append(rendered)
        return " ".join(parts)[:limit]
    if isinstance(value, list):
        return " ".join(_plain(item, limit) for item in value[:30])[:limit]
    return ""


def _list_projects():
    data = _request("/rest/api/3/project/search", {"maxResults": 50, "orderBy": "name"})
    rows = data.get("values", []) if isinstance(data, dict) else []
    if not rows:
        return "No Jira projects were returned for this account."
    return "Jira projects (up to 30):\n" + "\n".join(
        f"- {p.get('key')} — {p.get('name')} | {p.get('projectTypeKey', 'unknown type')} | "
        f"{(p.get('self') or '')}"
        for p in rows[:30]
    )


def _looks_like_jql(value: str) -> bool:
    """Recognise common JQL field/operator prefixes without mistaking plain text for JQL."""
    return bool(re.match(
        r"(?is)^\s*(?:project|assignee|status|reporter|text|issuetype|labels|sprint|"
        r"created|updated|priority|resolution|key|parent|duedate|fixversion|component)"
        r"\s*(?:=|!=|~|!~|>=|<=|>|<|\bin\b|\bnot\s+in\b|\bis\b|\bis\s+not\b)\s*",
        value,
    ))


def _search_issues(query, project_key):
    text = str(query or "").strip()
    project = str(project_key or "").strip().upper()
    if not text and not project:
        raise ValueError("Provide a search phrase, JQL query or project key.")
    if len(text) > 500:
        raise ValueError("Jira search text is too long (maximum 500 characters).")
    if project and not re.fullmatch(r"[A-Z][A-Z0-9_]{1,19}", project):
        raise ValueError("Project key contains unsupported characters.")
    if _looks_like_jql(text):
        jql = text
        if project:
            order = re.search(r"(?i)\s+ORDER\s+BY\s+", jql)
            clause = f"project = {project}"
            if order:
                jql = f"({jql[:order.start()].strip()}) AND {clause}" + jql[order.start():]
            else:
                jql = f"({jql}) AND {clause} ORDER BY updated DESC"
    else:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        clause = f'text ~ "{escaped}"' if text else ""
        jql = " AND ".join(part for part in (
            f"project = {project}" if project else "",
            clause,
        ) if part) + " ORDER BY updated DESC"
    data = _request("/rest/api/3/search/jql", {
        "jql": jql, "maxResults": 25,
        "fields": "summary,status,assignee,priority,updated,issuetype",
    })
    issues = data.get("issues", []) if isinstance(data, dict) else []
    if not issues:
        return "No Jira issues matched that search."
    lines = []
    for issue in issues[:25]:
        fields = issue.get("fields") or {}
        status = (fields.get("status") or {}).get("name", "unknown")
        assignee = (fields.get("assignee") or {}).get("displayName", "unassigned")
        priority = (fields.get("priority") or {}).get("name", "not set")
        lines.append(
            f"- {issue.get('key')} — {fields.get('summary', '(no summary)')} | "
            f"{status} | {assignee} | priority {priority}"
        )
    return f"Jira issue results (up to 25; JQL: {jql[:240]}):\n" + "\n".join(lines)


def _get_issue(issue_key):
    key = str(issue_key or "").strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,19}-[1-9][0-9]{0,8}", key):
        raise ValueError("Provide a valid Jira issue key such as DEMO-123.")
    data = _request("/rest/api/3/issue/" + urllib.parse.quote(key, safe=""), {
        "fields": "summary,description,status,assignee,reporter,priority,labels,issuetype,created,updated"
    })
    fields = data.get("fields") or {}
    def named(field, fallback="not set"):
        value = fields.get(field)
        return value.get("name") or value.get("displayName") or fallback if isinstance(value, dict) else fallback
    labels = fields.get("labels") or []
    return (
        f"Jira issue {data.get('key', key)}\n"
        f"Summary: {fields.get('summary', 'not reported')}\n"
        f"Type: {named('issuetype')} | Status: {named('status')} | Priority: {named('priority')}\n"
        f"Assignee: {named('assignee', 'unassigned')} | Reporter: {named('reporter')}\n"
        f"Labels: {', '.join(str(x) for x in labels[:20]) or 'none'}\n"
        f"Created: {fields.get('created', 'unknown')} | Updated: {fields.get('updated', 'unknown')}\n"
        f"Description: {_plain(fields.get('description'), 1200) or 'No plain-text description returned.'}\n"
        "Read-only inspection completed; no Jira data was changed."
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    try:
        if operation == "list_projects":
            return _list_projects()
        if operation == "search_issues":
            return _search_issues(parameters.get("query"), parameters.get("project_key"))
        if operation == "get_issue":
            return _get_issue(parameters.get("issue_key"))
        return "Unknown Jira operation."
    except Exception as exc:
        return f"Jira could not complete {operation}: {exc}"
