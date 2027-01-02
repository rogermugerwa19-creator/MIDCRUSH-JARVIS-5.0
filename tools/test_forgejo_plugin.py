"""Offline tests for the read-only Forgejo/Gitea connector."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("forgejo_tested", ROOT / "plugins" / "forgejo.py")
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


def test_instance_url_requires_https_and_rejects_credentials():
    assert PLUGIN._base_url("https://codeberg.org/") == "https://codeberg.org"
    for value in ("http://codeberg.org", "https://user:pass@host.test", "https://host.test/path",
                  "https://host.test?token=x", "not-a-url"):
        try:
            PLUGIN._base_url(value)
        except ValueError:
            continue
        raise AssertionError(f"accepted unsafe instance URL: {value!r}")


def test_public_search_and_authenticated_repository_listing():
    old_credentials, old_request = PLUGIN._credentials, PLUGIN._request
    calls = []
    PLUGIN._credentials = lambda: ("https://codeberg.org", "")
    PLUGIN._request = lambda path, params=None, base=None, token=None: (
        calls.append((path, params, base, token)) or {
            "data": [{"full_name": "team/project", "description": "Desktop app",
                      "private": False, "default_branch": "main",
                      "html_url": "https://codeberg.org/team/project"}]
        }
    )
    try:
        public = PLUGIN._list_repositories("desktop")
        assert "team/project" in public
        assert calls[0][0] == "/repos/search" and calls[0][1]["q"] == "desktop"
        PLUGIN._credentials = lambda: ("https://codeberg.org", "saved-token")
        PLUGIN._request = lambda path, params=None, base=None, token=None: (
            calls.append((path, params, base, token)) or [{
                "full_name": "team/private", "private": True, "default_branch": "main"
            }]
        )
        private = PLUGIN._list_repositories("")
    finally:
        PLUGIN._credentials, PLUGIN._request = old_credentials, old_request
    assert "team/private" in private
    assert calls[-1][0] == "/user/repos" and calls[-1][3] == "saved-token"


def test_branch_commit_and_issue_views():
    original = PLUGIN._request
    def fake(path, params=None, base=None, token=None):
        if path.endswith("/branches"):
            return [{"name": "main", "commit": {"id": "abcdef1234567890"}}]
        if path.endswith("/commits"):
            return [{"sha": "1234567890abcdef", "commit": {
                "message": "Improve JARVIS", "author": {"date": "2026-12-26"}
            }}]
        return [{"number": 4, "title": "Screen controls", "state": "open",
                 "html_url": "https://codeberg.org/team/project/issues/4"}]
    PLUGIN._request = fake
    try:
        branches = PLUGIN._list_branches("team", "project")
        commits = PLUGIN._list_commits("team", "project", "main")
        issues = PLUGIN._list_items("team", "project", "open", False)
        pulls = PLUGIN._list_items("team", "project", "open", True)
    finally:
        PLUGIN._request = original
    assert "main" in branches and "abcdef123456" in branches
    assert "Improve JARVIS" in commits
    assert "#4 Screen controls" in issues and "#4 Screen controls" in pulls


def test_safe_paths_and_read_only_contract():
    for owner, repo in (("../other", "repo"), ("team", "../secret"), ("", "repo")):
        try:
            PLUGIN._repo_path(owner, repo)
        except ValueError:
            continue
        raise AssertionError("accepted unsafe repository identifier")
    for path in ("../secret", "/etc/passwd", "src/../../secret", "src//main.py"):
        try:
            PLUGIN._read_file("team", "repo", "main", path)
        except ValueError:
            continue
        raise AssertionError(f"accepted unsafe path: {path!r}")
    assert PLUGIN.PLUGIN_SETTINGS["fields"][1]["secure"] is True
    assert PLUGIN.PLUGIN_SETTINGS["namespace"] == "forgejo"
    source = (ROOT / "plugins" / "forgejo.py").read_text(encoding="utf-8")
    assert "requests.post" not in source and "requests.patch" not in source
    assert "requests.delete" not in source


def test_file_read_is_bounded_and_rejects_binary_content():
    old_credentials = PLUGIN._credentials
    old_requests = sys.modules.get("requests")
    secure_requests = types.ModuleType("requests")
    class Response:
        status_code = 200
        def __init__(self, content):
            self.content = content
        def raise_for_status(self):
            return None
    current = {"content": b"hello from Codeberg"}
    calls = []
    secure_requests.get = lambda url, **kwargs: (
        calls.append((url, kwargs)) or Response(current["content"])
    )
    sys.modules["requests"] = secure_requests
    PLUGIN._credentials = lambda: ("https://codeberg.org", "test-token")
    try:
        result = PLUGIN._read_file("team", "project", "main", "src/app.py")
        assert "hello from Codeberg" in result
        assert calls[0][1]["params"] == {"ref": "main"}
        assert calls[0][1]["headers"]["Authorization"] == "token test-token"
        for raw in (b"x" * (128 * 1024 + 1), b"\x00", b"\xff"):
            current["content"] = raw
            try:
                PLUGIN._read_file("team", "project", "main", "src/app.py")
            except ValueError:
                continue
            raise AssertionError("accepted oversized or binary repository content")
    finally:
        PLUGIN._credentials = old_credentials
        if old_requests is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old_requests


if __name__ == "__main__":
    for fn in (test_instance_url_requires_https_and_rejects_credentials,
               test_public_search_and_authenticated_repository_listing,
               test_branch_commit_and_issue_views, test_safe_paths_and_read_only_contract,
               test_file_read_is_bounded_and_rejects_binary_content):
        fn()
        print("PASS", fn.__name__)
    print("All Forgejo/Gitea connector tests passed.")
