"""Read-only multi-provider repository connector for GitLab and Bitbucket Cloud.

Credentials are protected with Windows DPAPI. All operations are GET-only:
no commits, comments, issue creation, merges, branch changes or deletions.
"""
from __future__ import annotations

import urllib.parse

PLUGIN = {
    "name": "repository_hub",
    "description": (
        "Read-only GitLab and Bitbucket Cloud repository integration. List and "
        "search repositories, inspect repository summaries, list and search issues, "
        "list pull/merge requests, and inspect an individual issue or request. "
        "Use provider gitlab or bitbucket. No write, merge or delete operations."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "provider": {"type": "STRING", "enum": ["gitlab", "bitbucket"], "description": "Repository host."},
            "operation": {"type": "STRING", "enum": [
                "list_repositories", "repo_summary", "list_issues",
                "list_pull_requests", "get_issue", "get_pull_request", "search_issues",
                "list_branches", "list_commits", "read_file"
            ]},
            "query": {"type": "STRING", "description": "Repository or issue search text."},
            "owner": {"type": "STRING", "description": "GitLab namespace or Bitbucket workspace."},
            "repo": {"type": "STRING", "description": "Project path, repository slug or ID."},
            "number": {"type": "INTEGER", "description": "Issue or pull/merge request number or ID."},
            "branch": {"type": "STRING", "description": "Branch name for file reads or commit listing."},
            "path": {"type": "STRING", "description": "Repository-relative file path for read_file."},
            "state": {"type": "STRING", "enum": ["open", "closed", "all"], "description": "State filter; defaults to open."},
        },
        "required": ["provider", "operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "repository_hub",
    "title": "GitLab and Bitbucket accounts",
    "fields": [
        {"key": "gitlab_token", "label": "GitLab personal access token (read_api)", "type": "password",
         "secure": True, "placeholder": "Optional; encrypted on this Windows account"},
        {"key": "bitbucket_username", "label": "Bitbucket account email", "type": "text",
         "placeholder": "Atlassian account email address"},
        {"key": "bitbucket_token", "label": "Bitbucket API token", "type": "password",
         "secure": True, "placeholder": "Optional; encrypted on this Windows account"},
    ],
    "action": {"label": "CONNECT / TEST REPOSITORY ACCOUNTS", "run": None},
}


def _provider_label(provider: str) -> str:
    return {"gitlab": "GitLab", "bitbucket": "Bitbucket"}.get(provider, str(provider).title())


def _secrets():
    from plugins._secure_store import load_secret
    return (
        load_secret("gitlab_read_api_token") or "",
        load_secret("bitbucket_api_username") or "",
        load_secret("bitbucket_api_token") or "",
    )


def _connect(settings: dict):
    from plugins._secure_store import load_secret, save_secret
    import requests

    gitlab = str(settings.get("gitlab_token") or "").strip() or load_secret("gitlab_read_api_token") or ""
    bb_user = str(settings.get("bitbucket_username") or "").strip() or load_secret("bitbucket_api_username") or ""
    bb_token = str(settings.get("bitbucket_token") or "").strip() or load_secret("bitbucket_api_token") or ""
    verified = []
    try:
        if gitlab:
            response = requests.get("https://gitlab.com/api/v4/user",
                                    headers={"PRIVATE-TOKEN": gitlab}, timeout=(8, 15))
            response.raise_for_status()
            user = response.json().get("username", "account")
            verified.append(f"GitLab @{user}")
        if bb_user and bb_token:
            response = requests.get("https://api.bitbucket.org/2.0/user",
                                    auth=(bb_user, bb_token), timeout=(8, 15))
            response.raise_for_status()
            display = response.json().get("display_name", bb_user)
            verified.append(f"Bitbucket {display}")
        elif bb_user or bb_token:
            return False, "Bitbucket requires both the account email and API token."
        if not verified:
            return False, "Enter a GitLab read_api token, Bitbucket username plus API token, or both."
        if gitlab:
            save_secret("gitlab_read_api_token", gitlab)
        if bb_user and bb_token:
            save_secret("bitbucket_api_username", bb_user)
            save_secret("bitbucket_api_token", bb_token)
        return True, "Verified: " + "; ".join(verified) + ". Credentials encrypted with Windows DPAPI."
    except Exception as exc:
        return False, f"Repository account verification failed: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _request(provider: str, path: str, params=None):
    import requests
    gitlab, bb_user, bb_token = _secrets()
    if provider == "gitlab":
        if not gitlab:
            raise RuntimeError("GitLab is not connected. Add a personal access token with read_api scope in Plugins Hub.")
        url = "https://gitlab.com/api/v4" + path
        response = requests.get(url, params=params or {},
                                headers={"PRIVATE-TOKEN": gitlab}, timeout=(8, 20))
    elif provider == "bitbucket":
        if not bb_user or not bb_token:
            raise RuntimeError("Bitbucket is not connected. Add your username and API token in Plugins Hub.")
        url = "https://api.bitbucket.org/2.0" + path
        response = requests.get(url, params=params or {},
                                auth=(bb_user, bb_token), timeout=(8, 20))
    else:
        raise ValueError("Provider must be gitlab or bitbucket.")
    if response.status_code in (401, 403):
        raise RuntimeError(f"{_provider_label(provider)} denied access. Check the token and its read permissions.")
    response.raise_for_status()
    return response.json()


def _project(owner, repo):
    owner, repo = str(owner or "").strip(), str(repo or "").strip()
    if not owner or not repo or any(c in owner + repo for c in "\r\n\x00"):
        raise ValueError("Provide both a namespace/workspace and a repository/project.")
    if len(owner) > 200 or len(repo) > 300:
        raise ValueError("Repository identifiers are too long.")
    return owner, repo


def _state(value):
    value = str(value or "open").lower().strip()
    if value not in {"open", "closed", "all"}:
        raise ValueError("State must be open, closed or all.")
    return value


def _rows(data):
    return data if isinstance(data, list) else data.get("values", []) if isinstance(data, dict) else []


def _list_repositories(provider, query):
    needle = str(query or "").casefold().strip()
    if provider == "gitlab":
        rows = _request(provider, "/projects", {"membership": "true", "order_by": "last_activity_at",
                                                "sort": "desc", "per_page": 50})
        matches = [r for r in rows if not needle or needle in
                   (str(r.get("path_with_namespace", "")) + " " + str(r.get("description") or "")).casefold()]
        lines = [f"- {r.get('path_with_namespace')} | {r.get('visibility')} | "
                 f"updated {r.get('last_activity_at')} | {r.get('web_url')}" for r in matches[:20]]
    else:
        if not needle:
            raise ValueError("For Bitbucket, provide owner/workspace in the owner field to list its repositories.")
        data = _request(provider, f"/repositories/{urllib.parse.quote(needle, safe='')}",
                        {"pagelen": 50, "sort": "-updated_on"})
        rows = _rows(data)
        lines = [f"- {r.get('full_name') or r.get('slug')} | "
                 f"{(r.get('is_private') and 'private' or 'public')} | "
                 f"updated {r.get('updated_on', 'unknown')} | {(r.get('links') or {}).get('html', {}).get('href', '')}"
                 for r in rows[:20]]
    return f"{_provider_label(provider)} repositories (up to 20):\n" + ("\n".join(lines) if lines else "No matches found.")


def _repo_path(provider, owner, repo):
    owner, repo = _project(owner, repo)
    if provider == "gitlab":
        return "/projects/" + urllib.parse.quote(f"{owner}/{repo}", safe="")
    return f"/repositories/{urllib.parse.quote(owner, safe='')}/{urllib.parse.quote(repo, safe='')}"


def _summary(provider, owner, repo):
    data = _request(provider, _repo_path(provider, owner, repo))
    if provider == "gitlab":
        return (f"{data.get('path_with_namespace')}\nDescription: {data.get('description') or 'None'}\n"
                f"Default branch: {data.get('default_branch') or 'unknown'}\n"
                f"Visibility: {data.get('visibility')} | Stars: {data.get('star_count', 0)} | "
                f"Forks: {data.get('forks_count', 0)}\nURL: {data.get('web_url')}")
    main = data.get("mainbranch") or {}
    return (f"{data.get('full_name')}\nDescription: {data.get('description') or 'None'}\n"
            f"Default branch: {main.get('name', 'unknown')}\n"
            f"Visibility: {'private' if data.get('is_private') else 'public'}\n"
            f"URL: {(data.get('links') or {}).get('html', {}).get('href', '')}")


def _list_branches(provider, owner, repo):
    base = _repo_path(provider, owner, repo)
    if provider == "gitlab":
        rows = _request(provider, base + "/repository/branches", {"per_page": 50, "order_by": "name"})
        lines = [f"- {r.get('name')} | {'default' if r.get('default') else ''} | "
                 f"last commit {(r.get('commit') or {}).get('short_id', '')}" for r in rows[:30]]
    else:
        data = _request(provider, base + "/refs/branches", {"pagelen": 50, "sort": "name"})
        rows = _rows(data)
        lines = [f"- {r.get('name')} | latest commit {(r.get('target') or {}).get('hash', '')[:12]}"
                 for r in rows[:30]]
    return f"{_provider_label(provider)} branches in {owner}/{repo}:\n" + ("\n".join(lines) if lines else "No branches returned.")


def _list_commits(provider, owner, repo, branch):
    base = _repo_path(provider, owner, repo)
    branch = str(branch or "").strip()
    if provider == "gitlab":
        params = {"per_page": 25}
        if branch:
            params["ref_name"] = branch
        rows = _request(provider, base + "/repository/commits", params)
        lines = [f"- {r.get('short_id')} | {r.get('title')} | {r.get('author_name')} | {r.get('created_at')}"
                 for r in rows[:25]]
    else:
        params = {"pagelen": 25}
        if branch:
            params["include"] = branch
        data = _request(provider, base + "/commits", params)
        rows = _rows(data)
        lines = [f"- {str(r.get('hash', ''))[:12]} | {((r.get('message') or '').splitlines() or [''])[0]} | "
                 f"{(r.get('author') or {}).get('raw', '')}" for r in rows[:25]]
    suffix = f" ({branch})" if branch else ""
    return f"{_provider_label(provider)} commits in {owner}/{repo}{suffix}:\n" + ("\n".join(lines) if lines else "No commits returned.")


def _read_file(provider, owner, repo, branch, path):
    base = _repo_path(provider, owner, repo)
    branch = str(branch or "").strip()
    path = str(path or "").strip().replace("\\", "/")
    if not branch or not path:
        raise ValueError("Provide both a branch and repository-relative file path.")
    if path.startswith("/") or any(part in {".", ".."} for part in path.split("/")) or "\x00" in path:
        raise ValueError("The file path must stay inside the selected repository.")
    import requests
    gitlab, bb_user, bb_token = _secrets()
    if provider == "gitlab":
        url = "https://gitlab.com/api/v4" + base + "/repository/files/" + urllib.parse.quote(path, safe="") + "/raw"
        response = requests.get(url, params={"ref": branch}, headers={"PRIVATE-TOKEN": gitlab}, timeout=(8, 20))
    else:
        url = "https://api.bitbucket.org/2.0" + base + "/src/" + urllib.parse.quote(branch, safe="") + "/" + urllib.parse.quote(path, safe="/")
        response = requests.get(url, auth=(bb_user, bb_token), timeout=(8, 20))
    if response.status_code in (401, 403):
        raise RuntimeError(f"{_provider_label(provider)} denied access to this repository file.")
    response.raise_for_status()
    file_text = str(response.text or "")
    if len(file_text) > 16000:
        file_text = file_text[:16000] + "\n[Truncated at 16,000 characters.]"
    return f"File: {owner}/{repo}/{path} (branch {branch})\n\n{file_text or '[Empty file]'}"


def _list_items(provider, owner, repo, pull, state):
    base = _repo_path(provider, owner, repo)
    if provider == "gitlab":
        endpoint = "/merge_requests" if pull else "/issues"
        status = {"open": "opened", "closed": "closed", "all": "all"}[state]
        rows = _request(provider, base + endpoint, {"state": status, "per_page": 30, "order_by": "updated_at"})
        lines = [f"- !{r.get('iid')} {r.get('title')} | {r.get('state')} | {r.get('web_url')}"
                 if pull else f"- #{r.get('iid')} {r.get('title')} | {r.get('state')} | {r.get('web_url')}"
                 for r in rows[:25]]
    else:
        endpoint = "/pullrequests" if pull else "/issues"
        params = {"pagelen": 30, "sort": "-updated_on"}
        if state != "all":
            params["state"] = "OPEN" if state == "open" else "CLOSED"
        data = _request(provider, base + endpoint, params)
        rows = _rows(data)
        lines = [f"- #{r.get('id') or r.get('local_id')} {r.get('title')} | "
                 f"{str(r.get('state', '')).lower()} | "
                 f"{(r.get('links') or {}).get('html', {}).get('href', '')}" for r in rows[:25]]
    label = "pull/merge requests" if pull else "issues"
    return f"{_provider_label(provider)} {label} in {owner}/{repo}:\n" + ("\n".join(lines) if lines else f"No {state} {label} found.")


def _get_item(provider, owner, repo, number, pull):
    base = _repo_path(provider, owner, repo)
    try:
        number = int(number)
    except (TypeError, ValueError):
        raise ValueError("Provide a positive issue or request number.") from None
    if number < 1:
        raise ValueError("The item number must be positive.")
    if provider == "gitlab":
        endpoint = "merge_requests" if pull else "issues"
        data = _request(provider, f"{base}/{endpoint}/{number}")
        iid = data.get("iid", number)
        url = data.get("web_url", "")
        state = data.get("state", "unknown")
        author = (data.get("author") or {}).get("username", "unknown")
        body = data.get("description") or ""
        title = data.get("title") or "Untitled"
    else:
        endpoint = "pullrequests" if pull else "issues"
        data = _request(provider, f"{base}/{endpoint}/{number}")
        iid = data.get("id", number)
        url = (data.get("links") or {}).get("html", {}).get("href", "")
        state = data.get("state", "unknown")
        author = ((data.get("author") or {}).get("display_name") or "unknown")
        body = data.get("description") or ""
        title = data.get("title") or "Untitled"
    return (f"{_provider_label(provider)} {'pull/merge request' if pull else 'issue'} #{iid}: {title}\n"
            f"State: {state}\nAuthor: {author}\nDescription:\n{str(body)[:4000]}\nURL: {url}")


def _search(provider, owner, repo, query, state):
    query = str(query or "").strip()
    if not query:
        raise ValueError("Provide search words.")
    # Search only within the selected project. GitLab offers a scoped issue
    # search; Bitbucket's issue endpoint is fetched and filtered locally.
    base = _repo_path(provider, owner, repo)
    if provider == "gitlab":
        rows = _request(provider, base + "/issues", {"search": query, "state": {"open":"opened","closed":"closed","all":"all"}[state],
                                                       "per_page": 30})
    else:
        rows = _rows(_request(provider, base + "/issues", {"pagelen": 50}))
        rows = [r for r in rows if query.casefold() in str(r.get("title", "")).casefold()
                and (state == "all" or str(r.get("state", "")).lower() == ("open" if state == "open" else "closed"))]
    lines = [f"- #{r.get('iid') or r.get('id')} {r.get('title')} | {r.get('state')} | "
             f"{r.get('web_url') or (r.get('links') or {}).get('html', {}).get('href', '')}"
             for r in rows[:20]]
    return f"{_provider_label(provider)} issue search in {owner}/{repo}:\n" + ("\n".join(lines) if lines else "No matching issues found.")


def run(parameters: dict, player=None, session_memory=None) -> str:
    provider = str(parameters.get("provider") or "").strip().lower()
    operation = str(parameters.get("operation") or "").strip()
    if provider not in {"gitlab", "bitbucket"}:
        return "Choose provider gitlab or bitbucket."
    try:
        state = _state(parameters.get("state"))
        if operation == "list_repositories":
            return _list_repositories(provider, parameters.get("query") or parameters.get("owner"))
        if operation == "repo_summary":
            return _summary(provider, parameters.get("owner"), parameters.get("repo"))
        if operation in {"list_issues", "list_pull_requests"}:
            return _list_items(provider, parameters.get("owner"), parameters.get("repo"),
                               operation == "list_pull_requests", state)
        if operation in {"get_issue", "get_pull_request"}:
            return _get_item(provider, parameters.get("owner"), parameters.get("repo"),
                             parameters.get("number"), operation == "get_pull_request")
        if operation == "search_issues":
            return _search(provider, parameters.get("owner"), parameters.get("repo"),
                           parameters.get("query"), state)
        if operation == "list_branches":
            return _list_branches(provider, parameters.get("owner"), parameters.get("repo"))
        if operation == "list_commits":
            return _list_commits(provider, parameters.get("owner"), parameters.get("repo"),
                                 parameters.get("branch"))
        if operation == "read_file":
            return _read_file(provider, parameters.get("owner"), parameters.get("repo"),
                              parameters.get("branch"), parameters.get("path"))
        return "Unknown repository operation."
    except Exception as exc:
        return f"{_provider_label(provider)} could not complete {operation}: {exc}"
