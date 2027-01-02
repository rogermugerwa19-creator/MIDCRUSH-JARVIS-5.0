"""Offline tests for the read-only GitHub connector."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "github_plugin_tested", ROOT / "plugins" / "github.py"
)
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


class Response:
    def __init__(self, data, status=200):
        self._data = data
        self.status_code = status
        self.text = "mock response"

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_repository_list_filters_results():
    calls = []
    fake_requests = types.ModuleType("requests")
    fake_requests.get = lambda url, **kwargs: (
        calls.append((url, kwargs)) or Response([
            {"full_name": "owner/MIDCRUSH-JARVIS", "name": "MIDCRUSH-JARVIS",
             "description": "Desktop assistant", "private": True,
             "updated_at": "2026-12-26", "html_url": "https://github.com/owner/MIDCRUSH-JARVIS"},
            {"full_name": "owner/notes", "name": "notes", "description": "Personal notes",
             "private": False, "updated_at": "2026-12-25", "html_url": "https://github.com/owner/notes"},
        ])
    )
    old = sys.modules.get("requests")
    sys.modules["requests"] = fake_requests
    original = PLUGIN._token
    PLUGIN._token = lambda: "test-token"
    try:
        result = PLUGIN._list_repositories("assistant")
    finally:
        PLUGIN._token = original
        if old is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old
    assert "owner/MIDCRUSH-JARVIS" in result
    assert "owner/notes" not in result
    assert calls[0][1]["headers"]["Authorization"] == "Bearer test-token"


def test_pull_requests_are_read_only():
    fake_requests = types.ModuleType("requests")
    fake_requests.get = lambda url, **kwargs: Response([
        {"number": 4, "title": "Improve desktop controls", "state": "open",
         "html_url": "https://github.com/owner/repo/pull/4"}
    ])
    old = sys.modules.get("requests")
    sys.modules["requests"] = fake_requests
    original = PLUGIN._token
    PLUGIN._token = lambda: "test-token"
    try:
        result = PLUGIN._list_pull_requests("owner", "repo", "open")
    finally:
        PLUGIN._token = original
        if old is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old
    assert "#4 Improve desktop controls" in result
    assert not hasattr(PLUGIN, "_post")


def test_no_write_operations_are_exposed():
    operations = PLUGIN.PLUGIN["parameters"]["properties"]["operation"]["enum"]
    assert operations == [
        "list_repositories", "list_issues", "list_pull_requests", "repo_summary",
        "get_issue", "get_pull_request", "search_issues", "list_branches", "list_commits", "read_file",
    ]
    assert "create_issue" not in operations
    assert "merge_pull_request" not in operations


def test_token_field_is_marked_secure():
    token_field = PLUGIN.PLUGIN_SETTINGS["fields"][0]
    assert token_field["key"] == "token"
    assert token_field["secure"] is True
    assert callable(PLUGIN.PLUGIN_SETTINGS["action"]["run"])



def test_get_pull_request_includes_review_context():
    original = PLUGIN._request
    PLUGIN._request = lambda path, params=None: {
        "number": 8, "title": "Improve JARVIS controls", "state": "open",
        "user": {"login": "owner"}, "created_at": "2026-12-20",
        "updated_at": "2026-12-26", "labels": [{"name": "enhancement"}],
        "assignees": [{"login": "owner"}], "draft": True,
        "base": {"ref": "main"}, "head": {"ref": "upgrade"},
        "mergeable": False, "body": "Improve desktop automation.",
        "html_url": "https://github.com/owner/repo/pull/8",
    }
    try:
        result = PLUGIN._get_item("owner", "repo", 8, True)
    finally:
        PLUGIN._request = original
    assert "Pull request #8" in result
    assert "Draft: yes" in result
    assert "Base: main | Head: upgrade" in result
    assert "Labels: enhancement" in result


def test_search_issues_uses_repo_qualifier_and_state():
    original = PLUGIN._request
    calls = []
    def fake(path, params=None):
        calls.append((path, params))
        return {"items": [{"number": 3, "title": "Click target detection",
                           "state": "open", "html_url": "https://github.com/owner/repo/issues/3"}]}
    PLUGIN._request = fake
    try:
        result = PLUGIN._search_issues("owner", "repo", "click target", "open")
    finally:
        PLUGIN._request = original
    assert "#3 Click target detection" in result
    assert calls[0][0] == "/search/issues"
    assert "repo:owner/repo" in calls[0][1]["q"]
    assert "is:open" in calls[0][1]["q"]


def test_item_number_rejects_invalid_values():
    for value in (None, 0, -1, "not-a-number"):
        try:
            PLUGIN._item_number(value)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid item number: {value!r}")


def test_connect_saves_token_only_after_validation():
    calls, saved = [], []
    fake_requests = types.ModuleType("requests")
    fake_requests.get = lambda url, **kwargs: (
        calls.append((url, kwargs)) or Response({"login": "test-owner"})
    )
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda _name: None
    secure.save_secret = lambda name, value: saved.append((name, value))
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = fake_requests
    sys.modules["plugins._secure_store"] = secure
    try:
        ok, message = PLUGIN._connect({"token": "candidate-token"})
    finally:
        if old_requests is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old_requests
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert ok and "test-owner" in message
    assert calls[0][1]["headers"]["Authorization"] == "Bearer candidate-token"
    assert saved == [("github_pat", "candidate-token")]


def test_connect_does_not_replace_token_when_validation_fails():
    saved = []
    fake_requests = types.ModuleType("requests")
    fake_requests.get = lambda url, **kwargs: Response({"message": "Bad credentials"}, status=401)
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda _name: None
    secure.save_secret = lambda name, value: saved.append((name, value))
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = fake_requests
    sys.modules["plugins._secure_store"] = secure
    try:
        ok, message = PLUGIN._connect({"token": "invalid-token"})
    finally:
        if old_requests is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old_requests
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert not ok
    assert "failed" in message.lower()
    assert saved == []


def test_branch_listing_and_commit_history_are_read_only():
    original = PLUGIN._request
    calls = []
    def fake(path, params=None):
        calls.append((path, params))
        if path.endswith("/branches"):
            return [{"name": "main", "commit": {"sha": "abcdef1234567890"}}]
        return [{"sha": "1234567890abcdef", "commit": {
            "message": "Improve workspace", "author": {"date": "2026-12-26T10:00:00Z"}
        }}]
    PLUGIN._request = fake
    try:
        branches = PLUGIN._list_branches("owner", "repo")
        commits = PLUGIN._list_commits("owner", "repo", "main")
    finally:
        PLUGIN._request = original
    assert "main" in branches and "abcdef123456" in branches
    assert "Improve workspace" in commits and "1234567890ab" in commits
    assert calls[1][1]["sha"] == "main"


def test_repository_file_read_is_bounded_and_rejects_unsafe_paths():
    import base64
    original = PLUGIN._request
    calls = []
    PLUGIN._request = lambda path, params=None: (
        calls.append((path, params)) or {
            "type": "file", "size": 12, "encoding": "base64",
            "content": base64.b64encode(b"hello world!").decode("ascii"),
        }
    )
    try:
        result = PLUGIN._read_file("owner", "repo", "main", "src/app.py")
    finally:
        PLUGIN._request = original
    assert "hello world!" in result
    assert calls[0][1] == {"ref": "main"}
    assert "/contents/src/app.py" in calls[0][0]
    for path in ("../secrets", "/etc/passwd", "src/../../secret", "src//app.py"):
        try:
            PLUGIN._read_file("owner", "repo", "main", path)
        except ValueError:
            continue
        raise AssertionError(f"accepted unsafe repository path: {path!r}")


def test_repository_file_reader_rejects_binary_and_oversized_files():
    original = PLUGIN._request
    for item in (
        {"type": "file", "size": 200000, "encoding": "base64", "content": "AA=="},
        {"type": "file", "size": 4, "encoding": "base64", "content": "AA=="},
        {"type": "dir", "size": 0, "encoding": "none", "content": ""},
    ):
        PLUGIN._request = lambda path, params=None, item=item: item
        try:
            try:
                PLUGIN._read_file("owner", "repo", "main", "src/file.txt")
            except ValueError:
                pass
            else:
                raise AssertionError("accepted an oversized, binary or non-file path")
        finally:
            PLUGIN._request = original


if __name__ == "__main__":
    for test_fn in (
        test_repository_list_filters_results,
        test_pull_requests_are_read_only,
        test_no_write_operations_are_exposed,
        test_token_field_is_marked_secure,
        test_get_pull_request_includes_review_context,
        test_search_issues_uses_repo_qualifier_and_state,
        test_item_number_rejects_invalid_values,
        test_connect_saves_token_only_after_validation,
        test_connect_does_not_replace_token_when_validation_fails,
        test_branch_listing_and_commit_history_are_read_only,
        test_repository_file_read_is_bounded_and_rejects_unsafe_paths,
        test_repository_file_reader_rejects_binary_and_oversized_files,
    ):
        test_fn()
        print(f"PASS {test_fn.__name__}")
    print("All GitHub connector tests passed.")
