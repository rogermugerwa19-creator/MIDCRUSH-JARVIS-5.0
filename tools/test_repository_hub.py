"""Offline regression tests for the read-only GitLab/Bitbucket repository hub."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("repository_hub_tested", ROOT / "plugins" / "repository_hub.py")
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


class Response:
    def __init__(self, data, status=200, text=""):
        self.data, self.status_code, self.text = data, status, text
    def json(self):
        return self.data
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _requests_module(handler):
    module = types.ModuleType("requests")
    module.get = handler
    return module


def test_gitlab_project_path_is_encoded_and_read_only():
    calls = []
    old_requests = sys.modules.get("requests")
    old_secrets = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = _requests_module(
        lambda url, **kw: calls.append((url, kw)) or Response({
            "path_with_namespace": "team/app", "description": "Desktop project",
            "default_branch": "main", "visibility": "private", "star_count": 2,
            "forks_count": 1, "web_url": "https://gitlab.com/team/app"
        })
    )
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: "gitlab-test" if name == "gitlab_read_api_token" else None
    sys.modules["plugins._secure_store"] = secure
    try:
        result = PLUGIN._summary("gitlab", "team", "app")
    finally:
        if old_requests is None: sys.modules.pop("requests", None)
        else: sys.modules["requests"] = old_requests
        if old_secrets is None: sys.modules.pop("plugins._secure_store", None)
        else: sys.modules["plugins._secure_store"] = old_secrets
    assert "team/app" in result and "Default branch: main" in result
    assert "/projects/team%2Fapp" in calls[0][0]
    assert calls[0][1]["headers"]["PRIVATE-TOKEN"] == "gitlab-test"


def test_bitbucket_pull_request_list_uses_basic_auth():
    calls = []
    old_requests = sys.modules.get("requests")
    old_secrets = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = _requests_module(
        lambda url, **kw: calls.append((url, kw)) or Response({"values": [
            {"id": 12, "title": "Workspace support", "state": "OPEN",
             "links": {"html": {"href": "https://bitbucket.org/team/app/pull-requests/12"}}}
        ]})
    )
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: {"bitbucket_api_username": "user@example.com",
                                        "bitbucket_api_token": "bb-test"}.get(name)
    sys.modules["plugins._secure_store"] = secure
    try:
        result = PLUGIN._list_items("bitbucket", "team", "app", True, "open")
    finally:
        if old_requests is None: sys.modules.pop("requests", None)
        else: sys.modules["requests"] = old_requests
        if old_secrets is None: sys.modules.pop("plugins._secure_store", None)
        else: sys.modules["plugins._secure_store"] = old_secrets
    assert "#12 Workspace support" in result
    assert calls[0][1]["auth"] == ("user@example.com", "bb-test")
    assert calls[0][1]["params"]["state"] == "OPEN"


def test_invalid_item_numbers_and_provider_are_rejected():
    for value in (None, 0, -1, "abc"):
        try:
            PLUGIN._get_item("gitlab", "team", "app", value, False)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted invalid number {value!r}")
    assert "Choose provider" in PLUGIN.run({"provider": "unknown", "operation": "list_repositories"})


def test_connector_exposes_only_read_operations_and_secure_fields():
    operations = PLUGIN.PLUGIN["parameters"]["properties"]["operation"]["enum"]
    assert operations == [
        "list_repositories", "repo_summary", "list_issues", "list_pull_requests",
        "get_issue", "get_pull_request", "search_issues", "list_branches",
        "list_commits", "read_file",
    ]
    assert all(field.get("secure") for field in PLUGIN.PLUGIN_SETTINGS["fields"]
               if field["key"] in {"gitlab_token", "bitbucket_token"})
    assert PLUGIN.PLUGIN_SETTINGS["namespace"] == "repository_hub"
    assert "merge" not in operations and "delete" not in operations


def test_repository_file_reader_rejects_path_traversal():
    for path in ("../secrets.txt", "/etc/passwd", "src/../../secret"):
        try:
            PLUGIN._read_file("gitlab", "team", "app", "main", path)
        except ValueError:
            continue
        raise AssertionError(f"accepted unsafe repository path: {path!r}")


def test_branch_listing_formats_results():
    original = PLUGIN._request
    PLUGIN._request = lambda provider, path, params=None: [
        {"name": "main", "default": True, "commit": {"short_id": "abc123"}}
    ]
    try:
        result = PLUGIN._list_branches("gitlab", "team", "app")
    finally:
        PLUGIN._request = original
    assert "GitLab branches" in result and "main" in result and "abc123" in result


if __name__ == "__main__":
    for fn in (
        test_gitlab_project_path_is_encoded_and_read_only,
        test_bitbucket_pull_request_list_uses_basic_auth,
        test_invalid_item_numbers_and_provider_are_rejected,
        test_connector_exposes_only_read_operations_and_secure_fields,
        test_repository_file_reader_rejects_path_traversal,
        test_branch_listing_formats_results,
    ):
        fn()
        print("PASS", fn.__name__)
    print("All repository hub tests passed.")
