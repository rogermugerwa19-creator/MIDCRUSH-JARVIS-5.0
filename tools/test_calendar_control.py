"""Calendar compatibility plugin shares Google Workspace OAuth and confirmation."""
from unittest.mock import patch

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plugins import calendar_control as calendar
from plugins import google_workspace as workspace


def test_calendar_plugin_uses_shared_workspace_and_no_duplicate_settings():
    assert calendar.google is workspace
    assert not hasattr(calendar, "PLUGIN_SETTINGS")


def test_calendar_status_uses_shared_workspace_credentials():
    with patch.object(workspace, "_load_credentials", return_value=object()) as load:
        result = calendar.run({"action": "status"})
    load.assert_called_once_with()
    assert "status=done" in result


def test_calendar_list_uses_shared_workspace_api():
    with patch.object(workspace, "_calendar_upcoming", return_value="events") as upcoming:
        assert calendar.run({"action": "list"}) == "events"
    upcoming.assert_called_once_with()


def test_calendar_create_maps_fields_to_shared_workspace():
    params = {
        "action": "create", "summary": "Study session",
        "start": "2026-12-27T15:00:00+03:00",
        "end": "2026-12-27T16:00:00+03:00",
        "event_description": "Revision",
    }
    with patch.object(workspace, "_calendar_create", return_value="pending") as create:
        assert calendar.run(params) == "pending"
    create.assert_called_once_with({
        "event_title": "Study session",
        "event_start": "2026-12-27T15:00:00+03:00",
        "event_end": "2026-12-27T16:00:00+03:00",
        "event_description": "Revision",
    })


def test_calendar_delete_maps_event_id_to_shared_workspace():
    with patch.object(workspace, "_calendar_delete", return_value="pending") as delete:
        assert calendar.run({"action": "delete", "event_id": "event-123"}) == "pending"
    delete.assert_called_once_with({"event_id": "event-123"})


if __name__ == "__main__":
    tests = [
        test_calendar_plugin_uses_shared_workspace_and_no_duplicate_settings,
        test_calendar_status_uses_shared_workspace_credentials,
        test_calendar_list_uses_shared_workspace_api,
        test_calendar_create_maps_fields_to_shared_workspace,
        test_calendar_delete_maps_event_id_to_shared_workspace,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"All {len(tests)} Calendar shared-account tests passed.")
