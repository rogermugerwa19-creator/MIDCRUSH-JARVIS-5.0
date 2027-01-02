"""Offline tests for the Google Workspace connector; no account or network needed."""
import base64
import importlib.util
import sys
import types
from email import message_from_bytes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # The CI invokes this file from the tools/ directory.
SPEC = importlib.util.spec_from_file_location(
    "google_workspace_tested", ROOT / "plugins" / "google_workspace.py"
)
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


class _Request:
    def __init__(self, value):
        self.value = value

    def execute(self):
        return self.value


class _Drafts:
    def __init__(self):
        self.body = None

    def create(self, userId, body):
        self.body = body
        return _Request({"id": "draft-test-123"})


class _Users:
    def __init__(self, drafts):
        self._drafts = drafts

    def drafts(self):
        return self._drafts


class _Gmail:
    def __init__(self):
        self.drafts_api = _Drafts()

    def users(self):
        return _Users(self.drafts_api)


def test_gmail_draft_is_created_not_sent():
    api = _Gmail()
    original = PLUGIN._service
    PLUGIN._service = lambda name: api
    try:
        result = PLUGIN._gmail_draft({
            "to": "student@example.com",
            "subject": "Project update",
            "body": "The project draft is ready for review.",
        })
    finally:
        PLUGIN._service = original
    assert "draft-test-123" in result
    assert "NOT been sent" in result
    raw = api.drafts_api.body["message"]["raw"]
    decoded = base64.urlsafe_b64decode(raw.encode("ascii"))
    message = message_from_bytes(decoded)
    assert message["To"] == "student@example.com"
    assert message["Subject"] == "Project update"
    assert "ready for review" in message.get_payload(decode=True).decode()


def test_draft_requires_complete_fields():
    assert "needs a valid recipient" in PLUGIN._gmail_draft({
        "to": "not-an-email", "subject": "", "body": ""
    })


def test_google_api_versions_are_correct():
    calls = []
    fake_build = lambda name, version, **kwargs: calls.append((name, version)) or object()
    googleapiclient = types.ModuleType("googleapiclient")
    discovery = types.ModuleType("googleapiclient.discovery")
    discovery.build = fake_build
    googleapiclient.discovery = discovery
    old_package = sys.modules.get("googleapiclient")
    old_discovery = sys.modules.get("googleapiclient.discovery")
    sys.modules["googleapiclient"] = googleapiclient
    sys.modules["googleapiclient.discovery"] = discovery
    original = PLUGIN._load_credentials
    PLUGIN._load_credentials = lambda: object()
    try:
        for name in ("gmail", "calendar", "drive", "sheets", "youtube", "tasks"):
            PLUGIN._service(name)
    finally:
        PLUGIN._load_credentials = original
        if old_package is None:
            sys.modules.pop("googleapiclient", None)
        else:
            sys.modules["googleapiclient"] = old_package
        if old_discovery is None:
            sys.modules.pop("googleapiclient.discovery", None)
        else:
            sys.modules["googleapiclient.discovery"] = old_discovery
    assert calls == [
        ("gmail", "v1"), ("calendar", "v3"), ("drive", "v3"),
        ("sheets", "v4"), ("youtube", "v3"), ("tasks", "v1"),
    ]


def test_plugin_exposes_connect_button_and_read_only_scopes():
    assert callable(PLUGIN.PLUGIN_SETTINGS["action"]["run"])
    assert "https://www.googleapis.com/auth/spreadsheets" in PLUGIN._SCOPES
    assert "https://www.googleapis.com/auth/spreadsheets.readonly" not in PLUGIN._SCOPES
    assert "https://www.googleapis.com/auth/gmail.send" in PLUGIN._SCOPES
    assert "https://www.googleapis.com/auth/tasks" in PLUGIN._SCOPES



class _Messages:
    def __init__(self):
        self.sent = None

    def send(self, userId, body):
        self.sent = {"userId": userId, "body": body}
        return _Request({"id": "sent-message-456"})


class _SendUsers:
    def __init__(self, messages):
        self._messages = messages

    def messages(self):
        return self._messages


class _SendGmail:
    def __init__(self):
        self.messages_api = _Messages()

    def users(self):
        return _SendUsers(self.messages_api)


def test_gmail_send_waits_for_exact_hud_confirmation():
    import core.confirm as confirm
    api = _SendGmail()
    original_service = PLUGIN._service
    original_request = confirm.request
    original_pending = confirm.pending_title
    captured = {}
    def fake_request(**kwargs):
        captured.update(kwargs)
        return "[CONFIRMATION_PENDING]"
    confirm.request = fake_request
    confirm.pending_title = lambda: ""
    PLUGIN._service = lambda name: api
    try:
        result = PLUGIN._gmail_send({
            "to": "student@example.com",
            "subject": "Approved message",
            "body": "This exact text must be approved before sending.",
        })
        assert result == "[CONFIRMATION_PENDING]"
        assert api.messages_api.sent is None
        assert captured["title"] == "Send Gmail to student@example.com"
        assert "This exact text must be approved before sending." in captured["detail"]
        captured["run"]()
        assert api.messages_api.sent["userId"] == "me"
        raw = api.messages_api.sent["body"]["raw"]
        decoded = base64.urlsafe_b64decode(raw.encode("ascii"))
        message = message_from_bytes(decoded)
        assert message["To"] == "student@example.com"
        assert message["Subject"] == "Approved message"
        assert "This exact text must be approved before sending." in message.get_payload(decode=True).decode()
    finally:
        PLUGIN._service = original_service
        confirm.request = original_request
        confirm.pending_title = original_pending


def test_gmail_send_refuses_when_another_confirmation_is_pending():
    import core.confirm as confirm
    original_pending = confirm.pending_title
    original_service = PLUGIN._service
    confirm.pending_title = lambda: "Delete a file"
    PLUGIN._service = lambda name: (_ for _ in ()).throw(AssertionError("Gmail API must not be called"))
    try:
        result = PLUGIN._gmail_send({
            "to": "student@example.com", "subject": "Hello", "body": "Test"
        })
        assert "already awaiting confirmation" in result
    finally:
        confirm.pending_title = original_pending
        PLUGIN._service = original_service


def test_gmail_send_rejects_multiple_or_malformed_recipients():
    assert "exactly one valid recipient" in PLUGIN._gmail_send({
        "to": "one@example.com, two@example.com", "subject": "Hello", "body": "Test"
    })




class _Values:
    def __init__(self):
        self.update_args = None

    def update(self, **kwargs):
        self.update_args = kwargs
        return _Request({"updatedRange": "Sheet1!A1:B2", "updatedCells": 4})


class _Spreadsheets:
    def __init__(self):
        self.values_api = _Values()

    def values(self):
        return self.values_api


class _Sheets:
    def __init__(self):
        self.spreadsheets_api = _Spreadsheets()

    def spreadsheets(self):
        return self.spreadsheets_api


def test_sheets_write_waits_for_exact_confirmation_and_uses_raw_values():
    import core.confirm as confirm
    api = _Sheets()
    original_service = PLUGIN._service
    original_request = confirm.request
    original_pending = confirm.pending_title
    captured = {}
    confirm.request = lambda **kwargs: captured.update(kwargs) or "[CONFIRMATION_PENDING]"
    confirm.pending_title = lambda: ""
    PLUGIN._service = lambda name: api
    values = [["Name", "Score"], ["Alex", 95]]
    try:
        result = PLUGIN._sheets_write({
            "spreadsheet_id": "sheet-id-123", "range": "Sheet1!A1:B2", "values": __import__("json").dumps(values)
        })
        assert result == "[CONFIRMATION_PENDING]"
        assert api.spreadsheets_api.values_api.update_args is None
        assert "Alex" in captured["detail"] and "95" in captured["detail"]
        captured["run"]()
        args = api.spreadsheets_api.values_api.update_args
        assert args["spreadsheetId"] == "sheet-id-123"
        assert args["range"] == "Sheet1!A1:B2"
        assert args["valueInputOption"] == "RAW"
        assert args["body"]["values"] == values
    finally:
        PLUGIN._service = original_service
        confirm.request = original_request
        confirm.pending_title = original_pending


def test_sheets_write_refuses_invalid_or_oversized_ranges():
    invalid = PLUGIN._sheets_write({
        "spreadsheet_id": "id", "range": "A1:B2", "values": '[["x"]]'
    })
    assert "including the sheet name" in invalid
    ragged = PLUGIN._sheets_write({
        "spreadsheet_id": "id", "range": "Sheet1!A1:B2", "values": '[["a","b"],["c"]]'
    })
    assert "rectangular array" in ragged


def test_sheets_write_requires_exact_range_dimensions():
    result = PLUGIN._sheets_write({
        "spreadsheet_id": "id", "range": "Sheet1!A1:B2", "values": '[["only one"]]'
    })
    assert "range contains 2 rows by 2 columns" in result


def test_sheets_write_does_not_stack_confirmations():
    import core.confirm as confirm
    original_pending = confirm.pending_title
    original_service = PLUGIN._service
    confirm.pending_title = lambda: "Send Gmail"
    PLUGIN._service = lambda name: (_ for _ in ()).throw(AssertionError("Sheets API must not be called"))
    try:
        result = PLUGIN._sheets_write({
            "spreadsheet_id": "id", "range": "Sheet1!A1", "values": '[["hello"]]'
        })
        assert "already awaiting confirmation" in result
    finally:
        confirm.pending_title = original_pending
        PLUGIN._service = original_service



class _YouTubeChannels:
    def list(self, **kwargs):
        return _Request({"items": [{
            "snippet": {"title": "Midcrush Movies", "customUrl": "@midcrush"},
            "contentDetails": {"relatedPlaylists": {"uploads": "uploads-123"}},
        }]})


class _YouTubePlaylistItems:
    def list(self, **kwargs):
        assert kwargs["playlistId"] == "uploads-123"
        return _Request({"items": [{
            "snippet": {"title": "Latest upload", "publishedAt": "2026-12-25T12:00:00Z"},
            "contentDetails": {"videoId": "video-123"},
        }]})


class _YouTube:
    def channels(self):
        return _YouTubeChannels()

    def playlistItems(self):
        return _YouTubePlaylistItems()


def test_youtube_latest_uploads_reads_uploads_playlist():
    original = PLUGIN._service
    PLUGIN._service = lambda name: _YouTube()
    try:
        result = PLUGIN._youtube_latest_uploads()
    finally:
        PLUGIN._service = original
    assert "Midcrush Movies" in result
    assert "Latest upload" in result
    assert "https://www.youtube.com/watch?v=video-123" in result



class _DriveFiles:
    def __init__(self):
        self.list_args = None

    def list(self, **kwargs):
        self.list_args = kwargs
        return _Request({"files": [{
            "id": "file-1", "name": "Project notes",
            "mimeType": "application/vnd.google-apps.document",
            "modifiedTime": "2026-12-25T10:00:00Z",
            "webViewLink": "https://drive.google.com/file/d/file-1",
        }]})


class _Drive:
    def __init__(self):
        self.files_api = _DriveFiles()

    def files(self):
        return self.files_api


def test_drive_search_checks_name_and_indexed_content():
    api = _Drive()
    original = PLUGIN._service
    PLUGIN._service = lambda name: api
    try:
        result = PLUGIN._drive_search("project notes")
    finally:
        PLUGIN._service = original
    assert "Project notes" in result
    query = api.files_api.list_args["q"]
    assert "name contains 'project notes'" in query
    assert "fullText contains 'project notes'" in query




class _TasksResource:
    def __init__(self):
        self.insert_args = None
        self.patch_args = None

    def list(self, **kwargs):
        return _Request({"items": [
            {"id": "task-1", "title": "Revise project", "status": "needsAction", "notes": "Check sources."}
        ]})

    def insert(self, **kwargs):
        self.insert_args = kwargs
        return _Request({"id": "new-task", "title": kwargs["body"]["title"]})

    def patch(self, **kwargs):
        self.patch_args = kwargs
        return _Request({"id": kwargs["task"], "title": "Revise project", "status": "completed"})


class _TasksAPI:
    def __init__(self):
        self.resource = _TasksResource()

    def tasks(self):
        return self.resource


def test_tasks_list_reads_default_list():
    api = _TasksAPI()
    original = PLUGIN._service
    PLUGIN._service = lambda name: api
    try:
        result = PLUGIN._tasks_list({})
    finally:
        PLUGIN._service = original
    assert "Revise project" in result
    assert "task_id=task-1" in result


def test_tasks_create_requires_hud_confirmation():
    import core.confirm as confirm
    api = _TasksAPI()
    old_service, old_request, old_pending = PLUGIN._service, confirm.request, confirm.pending_title
    captured = {}
    PLUGIN._service = lambda name: api
    confirm.request = lambda **kwargs: captured.update(kwargs) or "[CONFIRMATION_PENDING]"
    confirm.pending_title = lambda: ""
    try:
        result = PLUGIN._tasks_create({"task_title": "Finish science notes", "task_notes": "Review chapter 4"})
        assert result == "[CONFIRMATION_PENDING]"
        assert api.resource.insert_args is None
        assert "Finish science notes" in captured["detail"]
        captured["run"]()
        assert api.resource.insert_args["tasklist"] == "@default"
        assert api.resource.insert_args["body"]["notes"] == "Review chapter 4"
    finally:
        PLUGIN._service, confirm.request, confirm.pending_title = old_service, old_request, old_pending


def test_tasks_complete_requires_confirmation():
    import core.confirm as confirm
    api = _TasksAPI()
    old_service, old_request, old_pending = PLUGIN._service, confirm.request, confirm.pending_title
    captured = {}
    PLUGIN._service = lambda name: api
    confirm.request = lambda **kwargs: captured.update(kwargs) or "[CONFIRMATION_PENDING]"
    confirm.pending_title = lambda: ""
    try:
        result = PLUGIN._tasks_complete({"task_id": "task-1"})
        assert result == "[CONFIRMATION_PENDING]"
        assert api.resource.patch_args is None
        captured["run"]()
        assert api.resource.patch_args["body"] == {"status": "completed"}
    finally:
        PLUGIN._service, confirm.request, confirm.pending_title = old_service, old_request, old_pending





class _CalendarEvents:
    def __init__(self):
        self.insert_args = None

    def insert(self, **kwargs):
        self.insert_args = kwargs
        return _Request({"id": "event-123", "summary": kwargs["body"]["summary"]})


class _CalendarAPI:
    def __init__(self):
        self.events_api = _CalendarEvents()

    def events(self):
        return self.events_api


def test_calendar_create_waits_for_exact_confirmation():
    import core.confirm as confirm
    api = _CalendarAPI()
    old_service, old_request, old_pending = PLUGIN._service, confirm.request, confirm.pending_title
    captured = {}
    PLUGIN._service = lambda name: api
    confirm.request = lambda **kwargs: captured.update(kwargs) or "[CONFIRMATION_PENDING]"
    confirm.pending_title = lambda: ""
    try:
        result = PLUGIN._calendar_create({
            "event_title": "Study session",
            "event_start": "2026-12-27T15:00:00+03:00",
            "event_end": "2026-12-27T16:00:00+03:00",
            "event_description": "Revise notes",
        })
        assert result == "[CONFIRMATION_PENDING]"
        assert api.events_api.insert_args is None
        assert "Study session" in captured["detail"]
        captured["run"]()
        args = api.events_api.insert_args
        assert args["calendarId"] == "primary"
        assert args["body"]["start"]["dateTime"] == "2026-12-27T15:00:00+03:00"
        assert args["body"]["description"] == "Revise notes"
    finally:
        PLUGIN._service, confirm.request, confirm.pending_title = old_service, old_request, old_pending


def test_calendar_create_rejects_invalid_or_reversed_times():
    assert "timezone offsets" in PLUGIN._calendar_create({
        "event_title": "Study", "event_start": "2026-12-27T15:00:00",
        "event_end": "2026-12-27T16:00:00",
    })
    assert "later than its start" in PLUGIN._calendar_create({
        "event_title": "Study", "event_start": "2026-12-27T16:00:00+03:00",
        "event_end": "2026-12-27T15:00:00+03:00",
    })




class _CalendarDeleteEvents:
    def __init__(self):
        self.deleted = None

    def get(self, **kwargs):
        return _Request({
            "summary": "Study session",
            "start": {"dateTime": "2026-12-27T15:00:00+03:00"},
            "end": {"dateTime": "2026-12-27T16:00:00+03:00"},
        })

    def delete(self, **kwargs):
        self.deleted = kwargs
        return _Request({})


class _CalendarDeleteAPI:
    def __init__(self):
        self.events_api = _CalendarDeleteEvents()

    def events(self):
        return self.events_api


def test_calendar_delete_waits_for_exact_confirmation():
    import core.confirm as confirm
    api = _CalendarDeleteAPI()
    old_service, old_request, old_pending = PLUGIN._service, confirm.request, confirm.pending_title
    captured = {}
    PLUGIN._service = lambda name: api
    confirm.request = lambda **kwargs: captured.update(kwargs) or "[CONFIRMATION_PENDING]"
    confirm.pending_title = lambda: ""
    try:
        result = PLUGIN._calendar_delete({"event_id": "event-123"})
        assert result == "[CONFIRMATION_PENDING]"
        assert api.events_api.deleted is None
        assert "Study session" in captured["detail"]
        assert "event-123" in captured["detail"]
        captured["run"]()
        assert api.events_api.deleted == {"calendarId": "primary", "eventId": "event-123"}
    finally:
        PLUGIN._service, confirm.request, confirm.pending_title = old_service, old_request, old_pending


def test_calendar_delete_rejects_missing_id_and_pending_confirmation():
    assert "valid Google Calendar event_id" in PLUGIN._calendar_delete({})
    import core.confirm as confirm
    old_pending = confirm.pending_title
    confirm.pending_title = lambda: "Send Gmail"
    try:
        result = PLUGIN._calendar_delete({"event_id": "event-123"})
        assert "already awaiting confirmation" in result
    finally:
        confirm.pending_title = old_pending


if __name__ == "__main__":
    tests = [
        test_gmail_draft_is_created_not_sent,
        test_sheets_write_waits_for_exact_confirmation_and_uses_raw_values,
        test_sheets_write_refuses_invalid_or_oversized_ranges,
        test_sheets_write_does_not_stack_confirmations,
        test_sheets_write_requires_exact_range_dimensions,
        test_gmail_send_waits_for_exact_hud_confirmation,
        test_gmail_send_refuses_when_another_confirmation_is_pending,
        test_gmail_send_rejects_multiple_or_malformed_recipients,
        test_draft_requires_complete_fields,
        test_google_api_versions_are_correct,
        test_plugin_exposes_connect_button_and_read_only_scopes,
        test_youtube_latest_uploads_reads_uploads_playlist,
        test_drive_search_checks_name_and_indexed_content,
        test_tasks_list_reads_default_list,
        test_tasks_create_requires_hud_confirmation,
        test_tasks_complete_requires_confirmation,
        test_calendar_create_waits_for_exact_confirmation,
        test_calendar_create_rejects_invalid_or_reversed_times,
        test_calendar_delete_waits_for_exact_confirmation,
        test_calendar_delete_rejects_missing_id_and_pending_confirmation,
    ]
    for test_fn in tests:
        test_fn()
        print(f"PASS {test_fn.__name__}")
    print(f"All {len(tests)} Google Workspace tests passed.")
