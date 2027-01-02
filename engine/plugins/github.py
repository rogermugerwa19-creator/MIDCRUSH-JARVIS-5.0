"""Read-only GitHub connector using a fine-grained personal access token.

The token is stored with Windows DPAPI, not in api_keys.json or the repository.
This first version can inspect repositories, issues and pull requests; it cannot
create, edit, merge or delete anything.
"""
from __future__ import annotations

import base64
import urllib.parse

PLUGIN = {
    "name": "github",
    "description": (
        "Read-only access to the user's GitHub repositories, issues and pull "
        "requests. Supports listing repositories, searching repository names, "
        "listing issues and pull requests, reading an individual issue or pull request, " 
        "searching issues, listing branches and recent commits, reading bounded repository text files, and repository summaries. It cannot "
        "write, merge, close or delete GitHub resources."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["list_repositories", "list_issues", "list_pull_requests", "repo_summary", "get_issue", "get_pull_request", "search_issues", "list_branches", "list_commits", "read_file"],
                "description": "Read-only GitHub operation.",
            },
            "query": {"type": "STRING", "description": "Optional repository name/description filter."},
            "owner": {"type": "STRING", "description": "Repository owner."},
            "repo": {"type": "STRING", "description": "Repository name."},
            "state": {
                "type": "STRING", "enum": ["open", "closed", "all"],
                "description": "Issue or pull-request state; defaults to open.",
            },
            "number": {"type": "INTEGER", "description": "Issue or pull-request number."},
            "branch": {"type": "STRING", "description": "Branch name for commit listing or file reads."},
            "path": {"type": "STRING", "description": "Repository-relative text file path for read_file."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "github",
    "title": "GitHub account (read-only)",
    "fields": [
        {
            "key": "token", "label": "Fine-grained GitHub access token",
            "type": "password", "secure": True,
            "placeholder": "Enter once; stored encrypted on this Windows account",
        },
    ],
    "action": {"label": "CONNECT / TEST GITHUB", "run": None},
}


def _token() -> str:
    from plugins._secure_store import load_secret
    token = load_secret("github_pat")
    if not token:
        raise RuntimeError("GitHub is not connected. Open Plugins Hub → Plugin Settings and connect it.")
    return token


def _request(path: str, params: dict | None = None, token: str | None = None):
    import requests
    url = "https://api.github.com" + path
    access_token = str(token or _token())
    response = requests.get(
        url,
        params=params or {},
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {access_token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=(8, 20),
    )
    if response.status_code == 401:
        raise RuntimeError("GitHub rejected the token. Check it and reconnect.")
    if response.status_code == 403:
        raise RuntimeError("GitHub denied access or the API rate limit was reached. Check token permissions.")
    response.raise_for_status()
    return response.json()


def _connect(settings: dict):
    token = str(settings.get("token") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        if not token:
            token = load_secret("github_pat") or ""
        if not token:
            return False, "Enter a fine-grained GitHub token with read-only repository, issue and pull-request permissions."
        # Validate the candidate credential before storing it. A typo must
        # not overwrite a previously working token.
        user = _request("/user", token=token)
        save_secret("github_pat", token)
        return True, f"Connected to GitHub as {user.get('login', 'account')}. Read-only access verified."
    except Exception as exc:
        return False, f"GitHub connection failed: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _repo_name(owner: str, repo: str) -> tuple[str, str]:
    owner = str(owner or "").strip()
    repo = str(repo or "").strip()
    if not owner or not repo or any(x in owner + repo for x in ("\n", "\r", "\x00")):
        raise ValueError("Provide both a valid repository owner and repository name.")
    return owner, repo


def _list_repositories(query: str) -> str:
    rows = _request("/user/repos", {"sort": "updated", "per_page": 50, "visibility": "all"})
    needle = query.strip().casefold()
    if needle:
        rows = [r for r in rows if needle in (r.get("name", "") + " " + (r.get("description") or "")).casefold()]
    if not rows:
        return "No matching GitHub repositories were found."
    return "GitHub repositories (up to 15):\n" + "\n".join(
        f"- {r.get('full_name')} | {r.get('private') and 'private' or 'public'} | "
        f"updated {r.get('updated_at', 'unknown')} | {r.get('html_url', '')}"
        for r in rows[:15]
    )


def _list_issues(owner: str, repo: str, state: str) -> str:
    owner, repo = _repo_name(owner, repo)
    rows = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}/issues",
        {"state": state, "per_page": 20},
    )
    rows = [r for r in rows if "pull_request" not in r]
    if not rows:
        return f"No {state} issues found in {owner}/{repo}."
    return f"Issues in {owner}/{repo}:\n" + "\n".join(
        f"- #{r.get('number')} {r.get('title')} | {r.get('state')} | "
        f"{r.get('html_url', '')}"
        for r in rows[:20]
    )


def _list_pull_requests(owner: str, repo: str, state: str) -> str:
    owner, repo = _repo_name(owner, repo)
    rows = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}/pulls",
        {"state": state, "per_page": 20, "sort": "updated", "direction": "desc"},
    )
    if not rows:
        return f"No {state} pull requests found in {owner}/{repo}."
    return f"Pull requests in {owner}/{repo}:\n" + "\n".join(
        f"- #{r.get('number')} {r.get('title')} | {r.get('state')} | "
        f"{r.get('html_url', '')}"
        for r in rows[:20]
    )


def _item_number(value) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("Provide a valid positive issue or pull-request number.") from None
    if number < 1:
        raise ValueError("Issue or pull-request number must be positive.")
    return number


def _get_item(owner: str, repo: str, number, pull: bool) -> str:
    owner, repo = _repo_name(owner, repo)
    number = _item_number(number)
    kind = "pulls" if pull else "issues"
    item = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}/{kind}/{number}"
    )
    labels = ", ".join(str(x.get("name") or "") for x in item.get("labels") or [])
    assignees = ", ".join(str(x.get("login") or "") for x in item.get("assignees") or [])
    lines = [
        f"{'Pull request' if pull else 'Issue'} #{number}: {item.get('title') or 'Untitled'}",
        f"State: {item.get('state', 'unknown')}",
        f"Author: {(item.get('user') or {}).get('login', 'unknown')}",
        f"Created: {item.get('created_at', 'unknown')} | Updated: {item.get('updated_at', 'unknown')}",
        f"Labels: {labels or 'none'}",
        f"Assignees: {assignees or 'none'}",
    ]
    if pull:
        lines.extend([
            f"Draft: {'yes' if item.get('draft') else 'no'}",
            f"Base: {(item.get('base') or {}).get('ref', 'unknown')} | Head: {(item.get('head') or {}).get('ref', 'unknown')}",
            f"Mergeable: {item.get('mergeable') if item.get('mergeable') is not None else 'not reported'}",
        ])
    body = str(item.get("body") or "").strip()
    if body:
        lines.extend(["", "Description:", body[:5000]])
    lines.append(f"URL: {item.get('html_url', '')}")
    return "\n".join(lines)


def _search_issues(owner: str, repo: str, query: str, state: str) -> str:
    owner, repo = _repo_name(owner, repo)
    query = str(query or "").strip()
    if not query:
        raise ValueError("Provide search words for GitHub issues.")
    qualifiers = f"repo:{owner}/{repo} {query}"
    if state != "all":
        qualifiers += f" is:{state}"
    data = _request("/search/issues", {"q": qualifiers, "per_page": 20, "sort": "updated"})
    rows = data.get("items") or []
    if not rows:
        return f"No matching {state} issues or pull requests found in {owner}/{repo}."
    return f"GitHub search results in {owner}/{repo}:\n" + "\n".join(
        f"- #{r.get('number')} {r.get('title')} | "
        f"{'pull request' if 'pull_request' in r else 'issue'} | "
        f"{r.get('state')} | {r.get('html_url', '')}"
        for r in rows[:20]
    )


def _repo_summary(owner: str, repo: str) -> str:
    owner, repo = _repo_name(owner, repo)
    r = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}"
    )
    return (
        f"{r.get('full_name')}\n"
        f"Description: {r.get('description') or 'No description'}\n"
        f"Default branch: {r.get('default_branch', 'unknown')}\n"
        f"Stars: {r.get('stargazers_count', 0)} | Forks: {r.get('forks_count', 0)}\n"
        f"Open issues: {r.get('open_issues_count', 0)}\n"
        f"URL: {r.get('html_url', '')}"
    )



def _list_branches(owner: str, repo: str) -> str:
    owner, repo = _repo_name(owner, repo)
    rows = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}/branches",
        {"per_page": 30},
    )
    if not rows:
        return f"No branches were returned for {owner}/{repo}."
    return f"Branches in {owner}/{repo}:\\n" + "\\n".join(
        f"- {row.get('name')} | commit {(row.get('commit') or {}).get('sha', '')[:12]}"
        for row in rows[:30]
    )


def _list_commits(owner: str, repo: str, branch: str) -> str:
    owner, repo = _repo_name(owner, repo)
    branch = str(branch or "").strip()
    if not branch or len(branch) > 255 or any(ch in branch for ch in ("\r", "\n", "\x00")):
        raise ValueError("Provide a valid branch name.")
    rows = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}/commits",
        {"sha": branch, "per_page": 20},
    )
    if not rows:
        return f"No commits were returned for {owner}/{repo} on {branch}."
    return f"Recent commits in {owner}/{repo} ({branch}):\\n" + "\\n".join(
        f"- {(row.get('sha') or '')[:12]} | "
        f"{((row.get('commit') or {}).get('message') or '').splitlines()[0][:180]} | "
        f"{((row.get('commit') or {}).get('author') or {}).get('date', 'unknown')}"
        for row in rows[:20]
    )


def _read_file(owner: str, repo: str, branch: str, path: str) -> str:
    owner, repo = _repo_name(owner, repo)
    branch = str(branch or "").strip()
    path = str(path or "").replace("\\", "/").strip()
    parts = path.split("/")
    if (not branch or len(branch) > 255 or any(ch in branch for ch in ("\r", "\n", "\x00"))
            or not path or len(path) > 1024 or path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)):
        raise ValueError("Provide a branch and a safe repository-relative file path.")
    encoded_path = "/".join(urllib.parse.quote(part, safe="") for part in parts)
    item = _request(
        f"/repos/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}/contents/{encoded_path}",
        {"ref": branch},
    )
    if item.get("type") != "file":
        raise ValueError("The requested repository path is not a single file.")
    size = int(item.get("size") or 0)
    if size > 128 * 1024:
        raise ValueError("File is larger than the 128 KB safe inspection limit.")
    encoded = item.get("content") or ""
    if item.get("encoding") != "base64" or not encoded:
        raise ValueError("GitHub did not return a supported text-file response.")
    try:
        content = base64.b64decode(encoded, validate=False).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        raise ValueError("The requested file is not valid UTF-8 text.") from None
    if "\x00" in content:
        raise ValueError("Binary files cannot be displayed in Workspace.")
    return (f"File: {owner}/{repo}/{path} (branch {branch})\\n"
            f"Showing up to 16,000 characters of {len(content)} total characters:\\n"
            + content[:16000])


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    state = str(parameters.get("state") or "open").strip().lower()
    if state not in {"open", "closed", "all"}:
        return "State must be open, closed or all."
    try:
        if operation == "list_repositories":
            return _list_repositories(str(parameters.get("query") or ""))
        if operation == "list_issues":
            return _list_issues(parameters.get("owner"), parameters.get("repo"), state)
        if operation == "list_pull_requests":
            return _list_pull_requests(parameters.get("owner"), parameters.get("repo"), state)
        if operation == "repo_summary":
            return _repo_summary(parameters.get("owner"), parameters.get("repo"))
        if operation == "get_issue":
            return _get_item(parameters.get("owner"), parameters.get("repo"), parameters.get("number"), False)
        if operation == "get_pull_request":
            return _get_item(parameters.get("owner"), parameters.get("repo"), parameters.get("number"), True)
        if operation == "search_issues":
            return _search_issues(parameters.get("owner"), parameters.get("repo"),
                                  parameters.get("query"), state)
        if operation == "list_branches":
            return _list_branches(parameters.get("owner"), parameters.get("repo"))
        if operation == "list_commits":
            return _list_commits(parameters.get("owner"), parameters.get("repo"), parameters.get("branch"))
        if operation == "read_file":
            return _read_file(parameters.get("owner"), parameters.get("repo"),
                              parameters.get("branch"), parameters.get("path"))
        return "Unknown GitHub operation."
    except Exception as exc:
        return f"GitHub could not complete {operation}: {exc}"
