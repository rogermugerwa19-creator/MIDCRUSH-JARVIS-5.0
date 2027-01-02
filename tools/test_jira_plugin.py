"""Offline regression tests for the read-only Jira Cloud connector."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("jira_plugin_tested", ROOT / "plugins" / "jira.py")
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


class Response:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status
    def json(self):
        return self.data
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_site_url_is_restricted_to_https_atlassian_cloud():
    assert PLUGIN._site("https://example.atlassian.net/") == "https://example.atlassian.net"
    for value in (
        "http://example.atlassian.net",
        "https://example.com",
        "https://user:pass@example.atlassian.net",
        "https://example.atlassian.net/path",
        "https://example.atlassian.net:8443",
    ):
        try:
            PLUGIN._site(value)
        except ValueError:
            continue
        raise AssertionError(f"accepted unsafe Jira site URL: {value!r}")


def test_issue_search_escapes_text_and_limits_results():
    calls = []
    original = PLUGIN._request
    PLUGIN._request = lambda path, params=None: (
        calls.append((path, params)) or {
            "issues": [{
                "key": "DEMO-12",
                "fields": {
                    "summary": "Login page bug",
                    "status": {"name": "Open"},
                    "assignee": {"displayName": "Alex"},
                    "priority": {"name": "High"},
                },
            }]
        }
    )
    try:
        result = PLUGIN._search_issues('login "page"', "DEMO")
    finally:
        PLUGIN._request = original
    assert calls[0][0] == "/rest/api/3/search/jql"
    assert 'project = DEMO' in calls[0][1]["jql"]
    assert '\\"page\\\"' in calls[0][1]["jql"]
    assert calls[0][1]["maxResults"] == 25
    assert "DEMO-12" in result and "Alex" in result and "High" in result


def test_jql_prefix_detection_and_project_scoping():
    assert PLUGIN._looks_like_jql("project = DEMO")
    assert PLUGIN._looks_like_jql("assignee in (currentUser())")
    assert not PLUGIN._looks_like_jql("the project is delayed")

    calls = []
    original = PLUGIN._request
    PLUGIN._request = lambda path, params=None: (
        calls.append((path, params)) or {"issues": []}
    )
    try:
        PLUGIN._search_issues("project = DEMO ORDER BY updated DESC", "OPS")
    finally:
        PLUGIN._request = original
    assert calls[0][1]["jql"] == "(project = DEMO) AND project = OPS ORDER BY updated DESC"


def test_issue_key_validation_prevents_path_injection():
    original = PLUGIN._request
    calls = []
    PLUGIN._request = lambda path, params=None: calls.append(path) or {"key": "DEMO-1", "fields": {}}
    try:
        for value in ("", "../admin", "DEMO-1/../../x", "DEMO-0", "demo-one"):
            try:
                PLUGIN._get_issue(value)
            except ValueError:
                continue
            raise AssertionError(f"accepted invalid issue key: {value!r}")
        PLUGIN._get_issue("DEMO-123")
    finally:
        PLUGIN._request = original
    assert calls == ["/rest/api/3/issue/DEMO-123"]


def test_connection_validates_before_saving_and_uses_secure_store():
    saved = []
    fake_requests = types.ModuleType("requests")
    fake_requests.get = lambda url, **kwargs: Response({"displayName": "Jira Tester"})
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda key: None
    secure.save_secret = lambda key, value: saved.append((key, value))
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = fake_requests
    sys.modules["plugins._secure_store"] = secure
    try:
        ok, message = PLUGIN._connect({
            "site_url": "https://example.atlassian.net",
            "account_email": "tester@example.com",
            "api_token": "test-token",
        })
    finally:
        if old_requests is None: sys.modules.pop("requests", None)
        else: sys.modules["requests"] = old_requests
        if old_secure is None: sys.modules.pop("plugins._secure_store", None)
        else: sys.modules["plugins._secure_store"] = old_secure
    assert ok and "Jira Tester" in message
    assert [row[0] for row in saved] == ["jira_site_url", "jira_account_email", "jira_api_token"]
    assert PLUGIN.PLUGIN_SETTINGS["fields"][2]["secure"] is True


if __name__ == "__main__":
    for fn in (
        test_site_url_is_restricted_to_https_atlassian_cloud,
        test_issue_search_escapes_text_and_limits_results,
        test_issue_key_validation_prevents_path_injection,
        test_connection_validates_before_saving_and_uses_secure_store,
    ):
        fn()
        print("PASS", fn.__name__)
    print("All Jira connector tests passed.")
