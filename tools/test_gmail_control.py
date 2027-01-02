"""Tests that the legacy Gmail tool shares the Google Workspace OAuth account."""
from unittest.mock import patch

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plugins import gmail_control as gmail
from plugins import google_workspace as workspace


def test_gmail_tool_uses_google_workspace_module_and_settings():
    assert gmail.google is workspace
    assert not hasattr(gmail, "PLUGIN_SETTINGS")


def test_gmail_status_checks_shared_workspace_token():
    with patch.object(workspace, "_load_credentials", return_value=object()) as load:
        result = gmail.run({"action": "status"})
    load.assert_called_once_with()
    assert "status=done" in result


def test_gmail_authorize_uses_workspace_connection_settings():
    with patch("memory.config_manager.get_plugin_config", return_value={"client_id": "client"}) as config, \
         patch.object(workspace, "_connect", return_value=(True, "connected")) as connect:
        result = gmail.run({"action": "authorize"})
    config.assert_called_once_with("google_workspace")
    connect.assert_called_once_with({"client_id": "client"})
    assert "status=done" in result


def test_gmail_search_and_draft_delegate_to_shared_api():
    with patch.object(workspace, "_gmail_search", return_value="messages") as search:
        assert gmail.run({"action": "search", "query": "from:alex", "max_results": 5}) == "messages"
    search.assert_called_once_with("from:alex", max_results=5)

    params = {"action": "draft", "to": "a@example.com", "subject": "Hi", "body": "Hello"}
    with patch.object(workspace, "_gmail_draft", return_value="drafted") as draft:
        assert gmail.run(params) == "drafted"
    draft.assert_called_once_with(params)


def test_gmail_send_delegates_to_confirmation_gated_workspace_sender():
    params = {"action": "send", "to": "a@example.com", "subject": "Hi", "body": "Hello"}
    with patch.object(workspace, "_gmail_send", return_value="[CONFIRMATION_PENDING]") as send:
        assert gmail.run(params) == "[CONFIRMATION_PENDING]"
    send.assert_called_once_with(params)


if __name__ == "__main__":
    tests = [
        test_gmail_tool_uses_google_workspace_module_and_settings,
        test_gmail_status_checks_shared_workspace_token,
        test_gmail_authorize_uses_workspace_connection_settings,
        test_gmail_search_and_draft_delegate_to_shared_api,
        test_gmail_send_delegates_to_confirmation_gated_workspace_sender,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"All {len(tests)} Gmail shared-account tests passed.")
