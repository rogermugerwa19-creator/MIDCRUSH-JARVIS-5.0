"""Read-only Azure DevOps connector for projects and Git repositories.

Only GET requests are used. A scoped Azure DevOps PAT is stored with Windows
DPAPI after the configured organization has been verified.
"""
from __future__ import annotations

import base64
import urllib.parse

PLUGIN = {
    "name": "azure_devops",
    "description": (
        "Read-only Azure DevOps access. List projects and Git repositories, inspect "
        "repository branches, recent commits and active pull requests. It cannot "
        "create work items, push commits, edit pipelines, approve or complete pull "
        "requests, change permissions, or delete resources."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {"type": "STRING", "enum": [
                "list_projects", "list_repositories", "list_branches",
                "list_commits", "list_pull_requests", "read_file"
            ]},
            "organization": {"type": "STRING", "description": "Azure DevOps organization name."},
            "project": {"type": "STRING", "description": "Project name or ID."},
            "repo": {"type": "STRING", "description": "Repository name or ID."},
            "branch": {"type": "STRING", "description": "Branch name for commit listing or file inspection."},
            "path": {"type": "STRING", "description": "Repository-relative path to a text file, such as src/app.py."},
            "query": {"type": "STRING", "description": "Optional project or repository name filter."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "azure_devops",
    "title": "Azure DevOps account (read-only)",
    "fields": [
        {"key": "organization", "label": "Azure DevOps organization",
         "type": "text", "placeholder": "Your organization name"},
        {"key": "personal_access_token", "label": "Azure DevOps scoped PAT",
         "type": "password", "secure": True,
         "placeholder": "Code: Read; Project and Team: Read"},
    ],
    "action": {"label": "CONNECT / TEST AZURE DEVOPS", "run": None},
}


def _org(value):
    value = str(value or "").strip()
    if not value or len(value) > 100 or any(ch in value for ch in ("/", "\\", "\r", "\n")):
        raise ValueError("Provide a valid Azure DevOps organization name.")
    return value


def _credentials():
    from plugins._secure_store import load_secret
    org = load_secret("azure_devops_organization") or ""
    pat = load_secret("azure_devops_pat") or ""
    if not org or not pat:
        raise RuntimeError("Azure DevOps is not connected. Configure the organization and read-only PAT in Plugins Hub.")
    return org, pat


def _request(org, path, params=None, pat=None):
    import requests
    org = _org(org)
    if not pat:
        saved_org, pat = _credentials()
        if saved_org.casefold() != org.casefold():
            raise RuntimeError("The requested organization does not match the connected Azure DevOps organization.")
    token = base64.b64encode((":" + pat).encode("utf-8")).decode("ascii")
    url = f"https://dev.azure.com/{urllib.parse.quote(org, safe='')}" + path
    response = requests.get(
        url, params=params or {},
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        timeout=(8, 20),
    )
    if response.status_code == 401:
        raise RuntimeError("Azure DevOps rejected the PAT. Reconnect with a valid scoped token.")
    if response.status_code == 403:
        raise RuntimeError("Azure DevOps denied this read. Check organization access and PAT scopes.")
    response.raise_for_status()
    return response.json()


def _connect(settings):
    org = str(settings.get("organization") or "").strip()
    pat = str(settings.get("personal_access_token") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        org = org or load_secret("azure_devops_organization") or ""
        pat = pat or load_secret("azure_devops_pat") or ""
        org = _org(org)
        if not pat:
            return False, "Enter a scoped Azure DevOps personal access token."
        data = _request(org, "/_apis/projects", {"api-version": "7.1", "$top": 1}, pat=pat)
        count = int(data.get("count") or len(data.get("value") or []))
        save_secret("azure_devops_organization", org)
        save_secret("azure_devops_pat", pat)
        return True, f"Connected to Azure DevOps organization '{org}'. Project read verified. Token encrypted with Windows DPAPI."
    except Exception as exc:
        return False, f"Azure DevOps connection failed: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _project(org, project):
    project = str(project or "").strip()
    if not project or len(project) > 200 or any(ch in project for ch in ("/", "\\", "\r", "\n")):
        raise ValueError("Provide a valid Azure DevOps project name or ID.")
    return urllib.parse.quote(project, safe="")


def _repo(org, project, repo):
    repo = str(repo or "").strip()
    if not repo or len(repo) > 200 or any(ch in repo for ch in ("/", "\\", "\r", "\n")):
        raise ValueError("Provide a valid Azure DevOps repository name or ID.")
    return urllib.parse.quote(repo, safe="")


def _list_projects(org, query):
    data = _request(org, "/_apis/projects", {"api-version": "7.1", "$top": 100})
    rows = data.get("value") or []
    needle = str(query or "").strip().casefold()
    rows = [p for p in rows if not needle or needle in str(p.get("name", "")).casefold()]
    if not rows:
        return "No matching Azure DevOps projects were found."
    return "Azure DevOps projects (up to 30):\\n" + "\\n".join(
        f"- {p.get('name')} | {p.get('state', 'unknown')} | id {p.get('id')}"
        for p in rows[:30]
    )


def _list_repositories(org, project, query):
    p = _project(org, project)
    data = _request(org, f"/{p}/_apis/git/repositories", {"api-version": "7.1"})
    rows = data.get("value") or []
    needle = str(query or "").strip().casefold()
    rows = [r for r in rows if not needle or needle in str(r.get("name", "")).casefold()]
    if not rows:
        return f"No matching Git repositories were found in Azure DevOps project {project}."
    return f"Git repositories in {project} (up to 30):\\n" + "\\n".join(
        f"- {r.get('name')} | id {r.get('id')} | default branch {r.get('defaultBranch', 'unknown')}"
        for r in rows[:30]
    )


def _list_branches(org, project, repo):
    p, r = _project(org, project), _repo(org, project, repo)
    data = _request(org, f"/{p}/_apis/git/repositories/{r}/refs",
                    {"filter": "heads/", "api-version": "7.1", "$top": 100})
    rows = data.get("value") or []
    if not rows:
        return f"No branches were returned for {project}/{repo}."
    return f"Branches in {project}/{repo} (up to 40):\\n" + "\\n".join(
        f"- {str(x.get('name', '')).removeprefix('refs/heads/')} | object {(x.get('objectId') or '')[:12]}"
        for x in rows[:40]
    )


def _list_commits(org, project, repo, branch):
    p, r = _project(org, project), _repo(org, project, repo)
    branch = str(branch or "").strip()
    if branch and (len(branch) > 255 or any(ch in branch for ch in ("\r", "\n", "\x00"))):
        raise ValueError("Provide a valid branch name.")
    params = {"api-version": "7.1", "$top": 20}
    if branch:
        params["searchCriteria.itemVersion.version"] = branch.removeprefix("refs/heads/")
        params["searchCriteria.itemVersion.versionType"] = "branch"
    data = _request(org, f"/{p}/_apis/git/repositories/{r}/commits", params)
    rows = data.get("value") or []
    if not rows:
        return f"No commits were returned for {project}/{repo}."
    return f"Recent commits in {project}/{repo}:\\n" + "\\n".join(
        f"- {(x.get('commitId') or '')[:12]} | {(x.get('comment') or '').splitlines()[0][:160]} | "
        f"{(x.get('author') or {}).get('date', 'unknown')}"
        for x in rows[:20]
    )


def _list_pull_requests(org, project, repo):
    p, r = _project(org, project), _repo(org, project, repo)
    data = _request(org, f"/{p}/_apis/git/repositories/{r}/pullrequests",
                    {"searchCriteria.status": "active", "api-version": "7.1", "$top": 30})
    rows = data.get("value") or []
    if not rows:
        return f"No active pull requests were returned for {project}/{repo}."
    return f"Active pull requests in {project}/{repo}:\\n" + "\\n".join(
        f"- !{x.get('pullRequestId')} {x.get('title')} | "
        f"{(x.get('createdBy') or {}).get('displayName', 'unknown')} | "
        f"{x.get('sourceRefName', '').removeprefix('refs/heads/')} → "
        f"{x.get('targetRefName', '').removeprefix('refs/heads/')}"
        for x in rows[:30]
    )



def _read_file(org, project, repo, branch, path):
    """Read one small UTF-8 text file from a selected Azure Repos branch."""
    p, r = _project(org, project), _repo(org, project, repo)
    branch = str(branch or "").strip()
    path = str(path or "").replace("\\", "/").strip()
    parts = path.split("/")
    if (not branch or len(branch) > 255
            or any(ch in branch for ch in ("\r", "\n", "\x00"))
            or not path or len(path) > 1024 or path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)):
        raise ValueError("Provide a branch and safe repository-relative file path.")
    import requests
    saved_org, pat = _credentials()
    if saved_org.casefold() != _org(org).casefold():
        raise RuntimeError("The requested organization does not match the connected Azure DevOps organization.")
    token = base64.b64encode((":" + pat).encode("utf-8")).decode("ascii")
    encoded_path = "/" + "/".join(urllib.parse.quote(part, safe="") for part in parts)
    url = f"https://dev.azure.com/{urllib.parse.quote(_org(org), safe='')}/{p}/_apis/git/repositories/{r}/items"
    response = requests.get(
        url,
        params={
            "path": encoded_path,
            "includeContentMetadata": "true",
            "download": "true",
            "versionDescriptor.version": branch.removeprefix("refs/heads/"),
            "versionDescriptor.versionType": "branch",
            "api-version": "7.1",
        },
        headers={"Authorization": f"Basic {token}", "Accept": "text/plain"},
        timeout=(8, 20),
    )
    if response.status_code == 401:
        raise RuntimeError("Azure DevOps rejected the PAT. Reconnect with a valid scoped token.")
    if response.status_code == 403:
        raise RuntimeError("Azure DevOps denied this file read. Check the PAT's Code: Read scope.")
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
    return f"File: {project}/{repo}/{path} ({branch})\n" + content[:16000]

def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    try:
        org = parameters.get("organization")
        project = parameters.get("project")
        repo = parameters.get("repo")
        if operation == "list_projects":
            return _list_projects(org or _credentials()[0], parameters.get("query"))
        if operation == "list_repositories":
            return _list_repositories(org or _credentials()[0], project, parameters.get("query"))
        if operation == "list_branches":
            return _list_branches(org or _credentials()[0], project, repo)
        if operation == "list_commits":
            return _list_commits(org or _credentials()[0], project, repo, parameters.get("branch"))
        if operation == "list_pull_requests":
            return _list_pull_requests(org or _credentials()[0], project, repo)
        if operation == "read_file":
            return _read_file(org or _credentials()[0], project, repo,
                              parameters.get("branch"), parameters.get("path"))
        return "Unknown Azure DevOps operation."
    except Exception as exc:
        return f"Azure DevOps could not complete {operation}: {exc}"
