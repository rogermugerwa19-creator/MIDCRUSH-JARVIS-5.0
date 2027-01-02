"""Offline tests for the read-only Supabase Management API connector."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("supabase_plugin_tested", ROOT / "plugins" / "supabase.py")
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


def test_project_listing_filters_without_exposing_secrets():
    original = PLUGIN._request
    PLUGIN._request = lambda path: [
        {"name": "Midcrush Movies", "ref": "abc123", "region": "eu-west-1",
         "status": "ACTIVE_HEALTHY", "created_at": "2026-01-01"},
        {"name": "Sandbox", "ref": "xyz789", "region": "us-east-1", "status": "INACTIVE"},
    ]
    try:
        result = PLUGIN._list_projects("midcrush")
    finally:
        PLUGIN._request = original
    assert "Midcrush Movies" in result and "Sandbox" not in result
    assert "sb_secret_" not in result and "sb_publishable_" not in result


def test_project_ref_is_encoded_and_project_metadata_is_read_only():
    calls = []
    original = PLUGIN._request
    PLUGIN._request = lambda path: (
        calls.append(path) or {"name": "Demo", "ref": "project123", "region": "eu-west-1",
                               "status": "ACTIVE_HEALTHY", "created_at": "2026-01-01",
                               "organization_id": "org123"}
    )
    try:
        result = PLUGIN._get_project("project123")
    finally:
        PLUGIN._request = original
    assert calls == ["/v1/projects/project123"]
    assert "Project ref: project123" in result
    assert "no database contents or secrets" in result.lower()


def test_branch_listing_and_path_validation():
    original = PLUGIN._request
    PLUGIN._request = lambda path: [
        {"name": "main", "status": "FUNCTIONAL", "is_default": True, "git_branch": "main"}
    ]
    try:
        result = PLUGIN._list_branches("project123")
    finally:
        PLUGIN._request = original
    assert "main" in result and "default True" in result
    for value in ("", "../other", "x/y", "x\x00y"):
        try:
            PLUGIN._project_ref(value)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid project ref: {value!r}")


def test_token_is_secure_and_connect_validates_before_saving():
    assert PLUGIN.PLUGIN_SETTINGS["fields"][0]["secure"] is True
    assert PLUGIN.PLUGIN_SETTINGS["namespace"] == "supabase"
    saved = []
    fake_requests = types.ModuleType("requests")
    fake_requests.get = lambda url, **kwargs: Response([
        {"name": "Demo", "ref": "project123"}
    ])
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: None
    secure.save_secret = lambda name, value: saved.append((name, value))
    old_requests = sys.modules.get("requests")
    old_secure = sys.modules.get("plugins._secure_store")
    sys.modules["requests"] = fake_requests
    sys.modules["plugins._secure_store"] = secure
    try:
        ok, message = PLUGIN._connect({"personal_access_token": "scoped-token"})
    finally:
        if old_requests is None: sys.modules.pop("requests", None)
        else: sys.modules["requests"] = old_requests
        if old_secure is None: sys.modules.pop("plugins._secure_store", None)
        else: sys.modules["plugins._secure_store"] = old_secure
    assert ok and "1 visible projects" in message
    assert saved == [("supabase_management_pat", "scoped-token")]


if __name__ == "__main__":
    for fn in (test_project_listing_filters_without_exposing_secrets,
               test_project_ref_is_encoded_and_project_metadata_is_read_only,
               test_branch_listing_and_path_validation,
               test_token_is_secure_and_connect_validates_before_saving):
        fn()
        print("PASS", fn.__name__)
    print("All Supabase connector tests passed.")
