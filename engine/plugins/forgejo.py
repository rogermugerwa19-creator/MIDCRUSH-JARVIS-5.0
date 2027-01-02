"""Read-only Forgejo/Gitea repository connector (including Codeberg).

Only GET requests are issued. The instance URL is user-configured and must use
HTTPS; access tokens are validated before being stored with Windows DPAPI.
"""
from __future__ import annotations

import urllib.parse
from urllib.parse import urlsplit, urlunsplit

PLUGIN = {
    "name": "forgejo",
    "description": (
        "Read-only Forgejo/Gitea repository integration, including Codeberg. "
        "List repositories, inspect summaries, branches, commits, issues and pull "
        "requests, and read bounded text files from a selected branch. It cannot "
        "create issues, write files, push commits, merge pull requests or delete data."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {"type": "STRING", "enum": [
                "list_repositories", "repo_summary", "list_branches", "list_commits",
                "list_issues", "list_pull_requests", "read_file"
            ]},
            "owner": {"type": "STRING", "description": "Repository owner or organization."},
            "repo": {"type": "STRING", "description": "Repository name."},
            "branch": {"type": "STRING", "description": "Branch name for commit listing or file reads."},
            "path": {"type": "STRING", "description": "Repository-relative path for text-file inspection."},
            "query": {"type": "STRING", "description": "Optional repository-name filter."},
            "state": {"type": "STRING", "enum": ["open", "closed", "all"]},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "forgejo",
    "title": "Forgejo / Gitea / Codeberg account",
    "fields": [
        {"key": "instance_url", "label": "Forgejo or Gitea instance URL",
         "type": "text", "optional": True, "placeholder": "https://codeberg.org"},
        {"key": "token", "label": "Personal access token (optional for public repositories)",
         "type": "password", "secure": True, "optional": True,
         "placeholder": "Read-only repository scope; encrypted locally"},
    ],
    "action": {"label": "CONNECT / TEST FORGEJO", "run": None},
}


def _base_url(value):
    value = str(value or "https://codeberg.org").strip().rstrip("/")
    parts = urlsplit(value)
    if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
            or parts.query or parts.fragment or parts.path not in ("", "/")):
        raise ValueError("Use a plain HTTPS instance URL, such as https://codeberg.org.")
    return urlunsplit(("https", parts.netloc, "", "", ""))


def _credentials():
    from plugins._secure_store import load_secret
    base = load_secret("forgejo_instance_url") or "https://codeberg.org"
    token = load_secret("forgejo_pat") or ""
    return _base_url(base), token


def _request(path, params=None, base=None, token=None):
    import requests
    if base is None:
        saved_base, saved_token = _credentials()
        base = saved_base
        token = token or saved_token
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"token {token}"
    response = requests.get(
        base + "/api/v1" + path, params=params or {}, headers=headers,
        timeout=(8, 20),
    )
    if response.status_code == 401:
        raise RuntimeError("The Forgejo/Gitea instance rejected the token. Reconnect it.")
    if response.status_code == 403:
        raise RuntimeError("The Forgejo/Gitea instance denied this read. Check repository access.")
    response.raise_for_status()
    return response.json()


def _connect(settings):
    base = str(settings.get("instance_url") or "").strip() or "https://codeberg.org"
    token = str(settings.get("token") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        base = _base_url(base)
        token = token or load_secret("forgejo_pat") or ""
        # /user verifies a supplied token; without a token, public API reachability
        # is checked against the public Codeberg Forgejo instance.
        if token:
            user = _request("/user", base=base, token=token)
            identity = user.get("login", "account")
        else:
            _request("/version", base=base)
            identity = "public read access"
        save_secret("forgejo_instance_url", base)
        if token:
            save_secret("forgejo_pat", token)
        return True, f"Connected to {base} ({identity}). Read-only connector; credentials protected with Windows DPAPI."
    except Exception as exc:
        return False, f"Forgejo/Gitea connection failed: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _part(value, label):
    value = str(value or "").strip()
    if not value or len(value) > 200 or any(ch in value for ch in ("/", "\\", "\r", "\n", "\x00")):
        raise ValueError(f"Provide a valid {label}.")
    return urllib.parse.quote(value, safe="")


def _repo_path(owner, repo):
    return f"/repos/{_part(owner, 'repository owner')}/{_part(repo, 'repository name')}"


def _list_repositories(query):
    base, token = _credentials()
    needle = str(query or "").strip()
    if token:
        rows = _request("/user/repos", {"limit": 50, "sort": "updated"},
                        base=base, token=token)
    else:
        if not needle:
            return "For public Codeberg/Gitea browsing, provide a repository search term; connect an account to list your own repositories."
        data = _request("/repos/search", {"q": needle, "limit": 50}, base=base)
        rows = data.get("data") or data.get("items") or []
    needle = needle.casefold()
    rows = [r for r in rows if not needle or needle in
            (str(r.get("full_name", "")) + " " + str(r.get("description") or "")).casefold()]
    if not rows:
        return "No matching repositories were returned. Connect an account to list private repositories."
    return "Forgejo/Gitea repositories (up to 25):\n" + "\n".join(
        f"- {r.get('full_name')} | {'private' if r.get('private') else 'public'} | "
        f"default {r.get('default_branch', 'unknown')} | {r.get('html_url', '')}"
        for r in rows[:25]
    )


def _repo_summary(owner, repo):
    r = _request(_repo_path(owner, repo))
    return (f"{r.get('full_name')}\nDescription: {r.get('description') or 'none'}\n"
            f"Default branch: {r.get('default_branch', 'unknown')}\n"
            f"Stars: {r.get('stars_count', 0)} | Forks: {r.get('forks_count', 0)}\n"
            f"Open issues: {r.get('open_issues_count', 0)}\nURL: {r.get('html_url', '')}")


def _list_branches(owner, repo):
    rows = _request(_repo_path(owner, repo) + "/branches", {"limit": 30})
    if not rows:
        return f"No branches were returned for {owner}/{repo}."
    return f"Branches in {owner}/{repo}:\n" + "\n".join(
        f"- {x.get('name')} | commit {(x.get('commit') or {}).get('id', '')[:12]}"
        for x in rows[:30]
    )


def _list_commits(owner, repo, branch):
    branch = str(branch or "").strip()
    if not branch or len(branch) > 255 or any(ch in branch for ch in ("\r", "\n", "\x00")):
        raise ValueError("Provide a valid branch name.")
    rows = _request(_repo_path(owner, repo) + "/commits", {"sha": branch, "limit": 20})
    if not rows:
        return f"No commits were returned for {owner}/{repo} on {branch}."
    return f"Recent commits in {owner}/{repo} ({branch}):\n" + "\n".join(
        f"- {(x.get('sha') or '')[:12]} | {(x.get('commit') or {}).get('message', '').splitlines()[0][:160]} | "
        f"{((x.get('commit') or {}).get('author') or {}).get('date', 'unknown')}"
        for x in rows[:20]
    )


def _list_items(owner, repo, state, pulls):
    if state not in {"open", "closed", "all"}:
        raise ValueError("State must be open, closed or all.")
    path = _repo_path(owner, repo) + ("/pulls" if pulls else "/issues")
    rows = _request(path, {"state": state, "limit": 20, "type": "issues"})
    if not rows:
        return f"No {state} {'pull requests' if pulls else 'issues'} were returned for {owner}/{repo}."
    return f"{'Pull requests' if pulls else 'Issues'} in {owner}/{repo}:\n" + "\n".join(
        f"- #{x.get('number')} {x.get('title')} | {x.get('state')} | {x.get('html_url', '')}"
        for x in rows[:20]
    )


def _read_file(owner, repo, branch, path):
    branch = str(branch or "").strip()
    path = str(path or "").replace("\\", "/").strip()
    parts = path.split("/")
    if (not branch or len(branch) > 255 or any(ch in branch for ch in ("\r", "\n", "\x00"))
            or not path or len(path) > 1024 or path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)):
        raise ValueError("Provide a branch and safe repository-relative file path.")
    encoded = "/".join(urllib.parse.quote(part, safe="") for part in parts)
    base, token = _credentials()
    import requests
    headers = {"Accept": "text/plain"}
    if token:
        headers["Authorization"] = f"token {token}"
    response = requests.get(
        base + "/api/v1" + _repo_path(owner, repo) + "/raw/" + encoded,
        params={"ref": branch}, headers=headers, timeout=(8, 20),
    )
    response.raise_for_status()
    raw = response.content
    if len(raw) > 128 * 1024:
        raise ValueError("File is larger than the 128 KB safe inspection limit.")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("Binary or non-UTF-8 files cannot be displayed.") from None
    if "\x00" in content:
        raise ValueError("Binary files cannot be displayed.")
    return f"File: {owner}/{repo}/{path} ({branch})\n" + content[:16000]


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    state = str(parameters.get("state") or "open").strip().lower()
    try:
        if operation == "list_repositories":
            return _list_repositories(parameters.get("query"))
        if operation == "repo_summary":
            return _repo_summary(parameters.get("owner"), parameters.get("repo"))
        if operation == "list_branches":
            return _list_branches(parameters.get("owner"), parameters.get("repo"))
        if operation == "list_commits":
            return _list_commits(parameters.get("owner"), parameters.get("repo"), parameters.get("branch"))
        if operation == "list_issues":
            return _list_items(parameters.get("owner"), parameters.get("repo"), state, False)
        if operation == "list_pull_requests":
            return _list_items(parameters.get("owner"), parameters.get("repo"), state, True)
        if operation == "read_file":
            return _read_file(parameters.get("owner"), parameters.get("repo"),
                              parameters.get("branch"), parameters.get("path"))
        return "Unknown Forgejo/Gitea operation."
    except Exception as exc:
        return f"Forgejo/Gitea could not complete {operation}: {exc}"
