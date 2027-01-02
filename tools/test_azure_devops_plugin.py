"""Offline tests for the read-only Azure DevOps connector."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("azure_devops_tested", ROOT / "plugins" / "azure_devops.py")
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


def test_project_and_repository_listing():
    original = PLUGIN._request
    calls = []
    def fake(org, path, params=None, pat=None):
        calls.append((org, path, params, pat))
        if path.endswith("/_apis/projects"):
            return {"count": 2, "value": [
                {"name": "MIDCRUSH", "id": "p1", "state": "wellFormed"},
                {"name": "Archive", "id": "p2", "state": "wellFormed"},
            ]}
        return {"value": [
            {"name": "JARVIS", "id": "r1", "defaultBranch": "refs/heads/main"},
            {"name": "Website", "id": "r2", "defaultBranch": "refs/heads/main"},
        ]}
    PLUGIN._request = fake
    try:
        projects = PLUGIN._list_projects("team", "mid")
        repos = PLUGIN._list_repositories("team", "MIDCRUSH", "jar")
    finally:
        PLUGIN._request = original
    assert "MIDCRUSH" in projects and "Archive" not in projects
    assert "JARVIS" in repos and "Website" not in repos
    assert calls[1][1].startswith("/MIDCRUSH/")


def test_branches_commits_and_pull_requests():
    original = PLUGIN._request
    def fake(org, path, params=None, pat=None):
        if path.endswith("/refs"):
            return {"value": [{"name": "refs/heads/main", "objectId": "abcdef1234567890"}]}
        if path.endswith("/commits"):
            return {"value": [{"commitId": "1234567890abcdef", "comment": "Improve app",
                               "author": {"date": "2026-12-26"}}]}
        return {"value": [{"pullRequestId": 9, "title": "Workspace update",
                           "createdBy": {"displayName": "Contributor"},
                           "sourceRefName": "refs/heads/feature", "targetRefName": "refs/heads/main"}]}
    PLUGIN._request = fake
    try:
        branches = PLUGIN._list_branches("team", "MIDCRUSH", "JARVIS")
        commits = PLUGIN._list_commits("team", "MIDCRUSH", "JARVIS", "main")
        prs = PLUGIN._list_pull_requests("team", "MIDCRUSH", "JARVIS")
    finally:
        PLUGIN._request = original
    assert "main" in branches and "abcdef123456" in branches
    assert "Improve app" in commits and "1234567890ab" in commits
    assert "!9 Workspace update" in prs and "feature → main" in prs


def test_organization_and_path_validation():
    for value in ("", "../other", "org/name", "org\nname"):
        try:
            PLUGIN._org(value)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid organization {value!r}")
    for value in ("", "../project", "project/name"):
        try:
            PLUGIN._project("org", value)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid project {value!r}")
    for value in ("", "../repo", "repo/name"):
        try:
            PLUGIN._repo("org", "project", value)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid repository {value!r}")


def test_connector_is_get_only_and_token_field_is_secure():
    assert PLUGIN.PLUGIN_SETTINGS["fields"][1]["secure"] is True
    assert PLUGIN.PLUGIN_SETTINGS["namespace"] == "azure_devops"
    assert PLUGIN.PLUGIN["parameters"]["properties"]["operation"]["enum"] == [
        "list_projects", "list_repositories", "list_branches",
        "list_commits", "list_pull_requests", "read_file",
    ]
    source = (ROOT / "plugins" / "azure_devops.py").read_text(encoding="utf-8")
    assert "requests.post" not in source and "requests.patch" not in source
    assert "requests.delete" not in source


def test_connect_validates_token_before_persisting():
    import sys
    import types
    saved = []
    requests = types.ModuleType("requests")
    class Response:
        status_code = 200
        def json(self):
            return {"count": 1, "value": [{"name": "Project"}]}
        def raise_for_status(self):
            return None
    calls = []
    requests.get = lambda url, **kwargs: (calls.append((url, kwargs)) or Response())
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda _name: None
    secure.save_secret = lambda name, value: saved.append((name, value))
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = requests
    sys.modules["plugins._secure_store"] = secure
    try:
        ok, message = PLUGIN._connect({
            "organization": "midcrush-org", "personal_access_token": "candidate-pat"
        })
    finally:
        if old_requests is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old_requests
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert ok and "verified" in message.lower()
    assert calls[0][1]["headers"]["Authorization"].startswith("Basic ")
    assert saved == [
        ("azure_devops_organization", "midcrush-org"),
        ("azure_devops_pat", "candidate-pat"),
    ]


def test_read_file_is_bounded_and_branch_scoped():
    import sys
    import types
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: {
        "azure_devops_organization": "team",
        "azure_devops_pat": "read-token",
    }.get(name)
    requests = types.ModuleType("requests")
    calls = []
    class Response:
        status_code = 200
        content = b"print('hello')"
        def raise_for_status(self):
            return None
    requests.get = lambda url, **kwargs: (calls.append((url, kwargs)) or Response())
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = requests
    sys.modules["plugins._secure_store"] = secure
    try:
        result = PLUGIN._read_file("team", "MIDCRUSH", "JARVIS", "main", "src/app.py")
    finally:
        if old_requests is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old_requests
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert "print('hello')" in result
    params = calls[0][1]["params"]
    assert params["path"] == "/src/app.py"
    assert params["versionDescriptor.version"] == "main"
    assert params["versionDescriptor.versionType"] == "branch"
    assert params["download"] == "true"


def test_read_file_rejects_traversal_binary_and_oversize():
    for path in ("../secret", "src/../secret", "/absolute", "src//app.py", ""):
        try:
            PLUGIN._read_file("team", "project", "repo", "main", path)
        except ValueError:
            continue
        raise AssertionError(f"accepted unsafe repository path {path!r}")

    import sys
    import types
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: {
        "azure_devops_organization": "team", "azure_devops_pat": "read-token"
    }.get(name)
    requests = types.ModuleType("requests")
    class Response:
        status_code = 200
        content = bytes([255, 254])
        def raise_for_status(self):
            return None
    requests.get = lambda *_a, **_k: Response()
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = requests
    sys.modules["plugins._secure_store"] = secure
    try:
        try:
            PLUGIN._read_file("team", "project", "repo", "main", "src/data.bin")
        except ValueError as exc:
            assert "Binary" in str(exc)
        else:
            raise AssertionError("binary file was accepted")
        Response.content = b"x" * (128 * 1024 + 1)
        try:
            PLUGIN._read_file("team", "project", "repo", "main", "src/large.txt")
        except ValueError as exc:
            assert "128 KB" in str(exc)
        else:
            raise AssertionError("oversized file was accepted")
    finally:
        if old_requests is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old_requests
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure


if __name__ == "__main__":
    for fn in (test_project_and_repository_listing, test_branches_commits_and_pull_requests,
               test_organization_and_path_validation, test_connector_is_get_only_and_token_field_is_secure,
               test_connect_validates_token_before_persisting, test_read_file_is_bounded_and_branch_scoped,
               test_read_file_rejects_traversal_binary_and_oversize):
        fn()
        print("PASS", fn.__name__)
    print("All Azure DevOps connector tests passed.")
