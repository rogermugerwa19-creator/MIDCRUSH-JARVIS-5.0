"""Google Workspace connector for JARVIS.

Uses the user's own Google OAuth Desktop application. OAuth refresh tokens are
stored with Windows DPAPI for the current Windows account; no Google password
is requested or stored. Gmail sending is parked behind the explicit HUD confirmation.
"""
from __future__ import annotations

import base64
import json
import os
import time
from email.message import EmailMessage
from pathlib import Path

_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/tasks",
]

PLUGIN = {
    "name": "google_workspace",
    "description": (
        "Use the user's connected Google account for Gmail message search and "
        "draft creation and confirmation-gated email sending, upcoming Calendar "
        "events, Drive file search, Sheets range reads and confirmation-gated cell updates, and YouTube channel "
        "details, statistics and latest uploads. Sending requires the user to press CONFIRM on the HUD. "
        "Do not use this tool for WhatsApp."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": [
                    "gmail_search", "gmail_create_draft", "gmail_send", "calendar_upcoming",
                    "drive_search", "sheets_read", "sheets_write", "youtube_channel", "youtube_latest_uploads",
                    "tasks_list", "tasks_create", "tasks_complete", "calendar_create", "calendar_delete",
                ],
                "description": "Google Workspace operation to perform.",
            },
            "query": {"type": "STRING", "description": "Gmail or Drive search query."},
            "to": {"type": "STRING", "description": "Recipient email for a Gmail draft."},
            "subject": {"type": "STRING", "description": "Subject for a Gmail draft or message."},
            "body": {"type": "STRING", "description": "Body for a Gmail draft or message."},
            "spreadsheet_id": {"type": "STRING", "description": "Google Sheets spreadsheet ID."},
            "range": {"type": "STRING", "description": "A1 range to read or update, e.g. Sheet1!A1:D20."},
            "event_title": {"type": "STRING", "description": "Title for a Google Calendar event."},
            "event_start": {"type": "STRING", "description": "RFC3339 event start datetime including timezone offset."},
            "event_end": {"type": "STRING", "description": "RFC3339 event end datetime including timezone offset."},
            "event_description": {"type": "STRING", "description": "Optional event description."},
            "event_id": {"type": "STRING", "description": "Google Calendar event ID to delete after confirmation."},
            "task_id": {"type": "STRING", "description": "Google Tasks task ID to complete."},
            "task_title": {"type": "STRING", "description": "Title of a task to create."},
            "task_notes": {"type": "STRING", "description": "Optional notes for a task."},
            "task_due": {"type": "STRING", "description": "Optional task due date in RFC3339 format."},
            "task_list_id": {"type": "STRING", "description": "Optional Google Tasks list ID; defaults to the user's default task list."},
            "values": {
                "type": "STRING",
                "description": "JSON-encoded two-dimensional array of cell values for a Sheets update, e.g. [[\"Name\",\"Score\"],[\"Alex\",95]]. Values are written as literal text/numbers, not formulas.",
            },
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "google_workspace",
    "title": "Google Workspace account",
    "fields": [
        {
            "key": "client_id", "label": "Google OAuth Desktop client ID",
            "type": "text", "placeholder": "....apps.googleusercontent.com",
        },
        {
            "key": "client_secret", "label": "Google OAuth Desktop client secret",
            "type": "password", "secure": True,
            "placeholder": "Enter once; stored encrypted on this Windows account",
        },
    ],
    "action": {"label": "CONNECT GOOGLE ACCOUNT", "run": None},
}


def _token_path() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("Google Workspace token storage requires Windows LOCALAPPDATA.")
    folder = Path(local) / "MIDCRUSH-JARVIS" / "credentials"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "google_workspace.dpapi"


def _protect_token(raw: bytes) -> bytes:
    try:
        import win32crypt
    except ImportError as exc:
        raise RuntimeError("Windows DPAPI support is unavailable; install the project's pywin32 dependency.") from exc
    return win32crypt.CryptProtectData(
        raw, "JARVIS Google Workspace OAuth token", None, None, None, 0
    )[1]


def _unprotect_token(encrypted: bytes) -> bytes:
    try:
        import win32crypt
    except ImportError as exc:
        raise RuntimeError("Windows DPAPI support is unavailable; install the project's pywin32 dependency.") from exc
    return win32crypt.CryptUnprotectData(encrypted, None, None, None, 0)[1]


def _save_credentials(credentials) -> None:
    raw = credentials.to_json().encode("utf-8")
    path = _token_path()
    temp = path.with_suffix(".tmp")
    temp.write_bytes(_protect_token(raw))
    os.replace(temp, path)


def _load_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    path = _token_path()
    if not path.exists():
        raise RuntimeError("Google account is not connected. Open Plugins Hub → Plugin Settings and connect it.")
    try:
        payload = json.loads(_unprotect_token(path.read_bytes()).decode("utf-8"))
        credentials = Credentials.from_authorized_user_info(payload, _SCOPES)
    except Exception as exc:
        raise RuntimeError(f"Could not unlock the saved Google token: {exc}") from exc
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        _save_credentials(credentials)
    if not credentials.valid:
        raise RuntimeError("Google sign-in has expired. Reconnect the account in Plugin Settings.")
    return credentials


def _connect(settings: dict):
    client_id = str(settings.get("client_id") or "").strip()
    client_secret = str(settings.get("client_secret") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        if not client_secret:
            client_secret = load_secret("google_oauth_client_secret") or ""
        if not client_id or not client_secret:
            return False, "Enter the OAuth Desktop client ID and client secret."
        save_secret("google_oauth_client_secret", client_secret)
        # Remove any client secret saved by earlier versions of the settings UI.
        from memory.config_manager import remove_plugin_config_keys
        remove_plugin_config_keys("google_workspace", ["client_secret"])
    except Exception as exc:
        return False, f"Secure credential storage is unavailable: {exc}"
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        client_config = {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        }
        flow = InstalledAppFlow.from_client_config(client_config, scopes=_SCOPES)
        credentials = flow.run_local_server(
            host="localhost", port=0, open_browser=True,
            authorization_prompt_message="Complete Google sign-in in your browser.",
            success_message="Google account connected. You may close this browser tab.",
            access_type="offline", prompt="consent",
        )
        _save_credentials(credentials)
        return True, "Google account connected. OAuth token protected with Windows DPAPI."
    except Exception as exc:
        return False, f"Google connection failed: {exc}"


# Plugin Settings calls this function in a worker thread.
PLUGIN_SETTINGS["action"]["run"] = _connect


def _service(name: str):
    from googleapiclient.discovery import build
    versions = {"gmail": "v1", "calendar": "v3", "drive": "v3",
                "sheets": "v4", "youtube": "v3", "tasks": "v1"}
    if name not in versions:
        raise ValueError("Unsupported Google API service.")
    return build(name, versions[name], credentials=_load_credentials(), cache_discovery=False)


def _gmail_search(query: str, max_results: int = 10) -> str:
    try:
        max_results = max(1, min(15, int(max_results)))
    except (TypeError, ValueError):
        max_results = 10
    api = _service("gmail")
    result = api.users().messages().list(
        userId="me", q=query or "in:anywhere", maxResults=max_results
    ).execute()
    messages = result.get("messages", [])
    if not messages:
        return "Gmail search found no messages."
    lines = []
    for item in messages:
        msg = api.users().messages().get(
            userId="me", id=item["id"], format="metadata",
            metadataHeaders=["From", "Subject", "Date"],
        ).execute()
        headers = {h["name"].lower(): h["value"] for h in msg.get("payload", {}).get("headers", [])}
        lines.append(
            f"- {headers.get('date', 'Date unknown')} | "
            f"{headers.get('from', 'Sender unknown')} | "
            f"{headers.get('subject', '(no subject)')} | {msg.get('snippet', '')[:220]}"
        )
    return "Gmail messages (up to 10):\n" + "\n".join(lines)


def _gmail_draft(parameters: dict) -> str:
    to = str(parameters.get("to") or "").strip()
    subject = str(parameters.get("subject") or "").strip()
    body = str(parameters.get("body") or "")
    if not to or "@" not in to or not subject or not body.strip():
        return "A Gmail draft needs a valid recipient, subject and message body."
    message = EmailMessage()
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    draft = _service("gmail").users().drafts().create(
        userId="me", body={"message": {"raw": encoded}}
    ).execute()
    return f"Created Gmail draft {draft.get('id', '')} for {to}. It has NOT been sent; review it in Gmail."


def _gmail_send(parameters: dict) -> str:
    """Send exactly one email, but only after the human approves its full contents."""
    from email.utils import parseaddr
    from core import confirm

    to = str(parameters.get("to") or "").strip()
    subject = str(parameters.get("subject") or "").strip()
    body = str(parameters.get("body") or "")
    _name, parsed_address = parseaddr(to)
    if (
        not to or parsed_address != to or "@" not in to
        or any(ch.isspace() for ch in to) or "," in to or ";" in to
        or not subject or not body.strip()
    ):
        return "A Gmail send needs exactly one valid recipient, a subject and a non-empty message body."
    if len(subject) > 250 or len(body) > 10000:
        return "The subject must be 250 characters or fewer and the message body 10,000 characters or fewer."
    pending = confirm.pending_title()
    if pending:
        return f"Another action is already awaiting confirmation ({pending}). Finish or cancel it before requesting an email send."

    message = EmailMessage()
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")

    def _perform_send() -> str:
        result = _service("gmail").users().messages().send(
            userId="me", body={"raw": encoded}
        ).execute()
        message_id = result.get("id", "")
        return f"Gmail reports the message was sent to {to}. Message ID: {message_id or 'not returned'}."

    detail = (
        f"Recipient: {to}\nSubject: {subject}\n\n"
        f"Message (exact text):\n{body}\n\n"
        "Press CONFIRM to send this email, or CANCEL to leave it unsent."
    )
    return confirm.request(
        key="google-gmail-send",
        title=f"Send Gmail to {to}",
        detail=detail,
        run=_perform_send,
    )


def _calendar_upcoming() -> str:
    from datetime import datetime, timezone
    api = _service("calendar")
    result = api.events().list(
        calendarId="primary",
        timeMin=datetime.now(timezone.utc).isoformat(),
        maxResults=10, singleEvents=True, orderBy="startTime",
    ).execute()
    events = result.get("items", [])
    if not events:
        return "No upcoming Google Calendar events were found."
    lines = []
    for event in events:
        start = event.get("start", {}).get("dateTime") or event.get("start", {}).get("date", "")
        lines.append(f"- {start} | {event.get('summary', '(untitled event)')}")
    return "Upcoming Google Calendar events:\n" + "\n".join(lines)


def _drive_search(query: str) -> str:
    q = "trashed = false"
    if query.strip():
        safe = query.replace("\\", "\\\\").replace("'", "\\'")
        q += f" and (name contains '{safe}' or fullText contains '{safe}')"
    result = _service("drive").files().list(
        q=q, pageSize=10, orderBy="modifiedTime desc",
        fields="files(id,name,mimeType,modifiedTime,webViewLink)",
    ).execute()
    files = result.get("files", [])
    if not files:
        return "Google Drive search found no files."
    return "Google Drive files:\n" + "\n".join(
        f"- {f.get('name')} | {f.get('mimeType')} | {f.get('modifiedTime')} | {f.get('webViewLink', '')}"
        for f in files
    )


def _sheets_read(parameters: dict) -> str:
    spreadsheet_id = str(parameters.get("spreadsheet_id") or "").strip()
    cell_range = str(parameters.get("range") or "").strip()
    if not spreadsheet_id or not cell_range:
        return "Reading Sheets needs a spreadsheet ID and A1 range."
    result = _service("sheets").spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=cell_range
    ).execute()
    values = result.get("values", [])
    if not values:
        return "That Google Sheets range is empty."
    return "Google Sheets values:\n" + "\n".join(
        " | ".join(str(cell) for cell in row) for row in values[:50]
    )


def _sheets_write(parameters: dict) -> str:
    """Update a bounded rectangular range only after the exact cells are approved."""
    from core import confirm

    spreadsheet_id = str(parameters.get("spreadsheet_id") or "").strip()
    cell_range = str(parameters.get("range") or "").strip()
    raw_values = parameters.get("values")
    try:
        values = json.loads(raw_values) if isinstance(raw_values, str) else raw_values
    except (TypeError, ValueError):
        return "The Sheets values must be valid JSON containing a two-dimensional array."
    if not spreadsheet_id or not cell_range or not isinstance(values, list) or not values:
        return "Writing Sheets needs a spreadsheet ID, A1 range and a non-empty two-dimensional values array."
    if len(spreadsheet_id) > 200 or len(cell_range) > 200:
        return "The spreadsheet ID or A1 range is too long."
    import re
    match = re.fullmatch(
        r"(?:'((?:[^']|'')+)'|([^!]+))!\$?([A-Z]{1,3})\$?([1-9]\d*)(?::\$?([A-Z]{1,3})\$?([1-9]\d*))?",
        cell_range,
    )
    if not match or any(ch in cell_range for ch in "\r\n"):
        return "Use a bounded cell A1 range including the sheet name, such as Sheet1!A1:B2."
    def _column_number(label):
        number = 0
        for char in label:
            number = number * 26 + ord(char) - 64
        return number
    start_col, start_row = _column_number(match.group(3)), int(match.group(4))
    end_col = _column_number(match.group(5) or match.group(3))
    end_row = int(match.group(6) or match.group(4))
    if end_col < start_col or end_row < start_row:
        return "The A1 range end must be after its start."
    rows_expected, cols_expected = end_row - start_row + 1, end_col - start_col + 1
    if len(values) > 50 or any(not isinstance(row, list) or not row for row in values):
        return "Sheets updates are limited to 50 non-empty rows."
    width = len(values[0])
    if width > 20 or any(len(row) != width for row in values):
        return "Provide a rectangular array with at most 20 columns; every row must have the same number of cells."
    if len(values) != rows_expected or width != cols_expected:
        return f"The values contain {len(values)} rows by {width} columns, but the selected A1 range contains {rows_expected} rows by {cols_expected} columns."
    if len(values) * width > 500:
        return "A single Sheets update is limited to 500 cells."
    for row in values:
        for value in row:
            if value is not None and not isinstance(value, (str, int, float, bool)):
                return "Cell values must be plain text, numbers, booleans or empty cells."
            if isinstance(value, str) and len(value) > 2000:
                return "Each text cell is limited to 2,000 characters."
    pending = confirm.pending_title()
    if pending:
        return f"Another action is already awaiting confirmation ({pending}). Finish or cancel it before requesting a Sheets update."

    preview = json.dumps(values, ensure_ascii=False, indent=2)
    detail = (
        f"Spreadsheet ID: {spreadsheet_id}\nRange: {cell_range}\n"
        f"Input mode: RAW (values are literal; formulas are not evaluated)\n"
        f"Exact cell values:\n{preview}\n\n"
        "Press CONFIRM to write these values to Google Sheets, or CANCEL to leave the sheet unchanged."
    )

    def _perform_write() -> str:
        result = _service("sheets").spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=cell_range,
            valueInputOption="RAW",
            body={"values": values},
        ).execute()
        return (
            f"Google Sheets updated {result.get('updatedRange', cell_range)}: "
            f"{result.get('updatedCells', len(values) * width)} cells written."
        )

    return confirm.request(
        key="google-sheets-write",
        title=f"Update Google Sheets: {cell_range}",
        detail=detail,
        run=_perform_write,
    )


def _youtube_channel() -> str:
    result = _service("youtube").channels().list(
        part="snippet,statistics,contentDetails", mine=True
    ).execute()
    channels = result.get("items", [])
    if not channels:
        return "No YouTube channel was returned for this Google account."
    channel = channels[0]
    stats = channel.get("statistics", {})
    return (
        f"YouTube channel: {channel.get('snippet', {}).get('title', 'Unknown')}\n"
        f"Custom URL: {channel.get('snippet', {}).get('customUrl', 'not set')}\n"
        f"Description: {str(channel.get('snippet', {}).get('description') or 'No description')[:500]}\n"
        f"Subscribers: {stats.get('subscriberCount', 'hidden')}; "
        f"views: {stats.get('viewCount', 'unknown')}; "
        f"videos: {stats.get('videoCount', 'unknown')}."
    )


def _youtube_latest_uploads() -> str:
    api = _service("youtube")
    channels = api.channels().list(
        part="contentDetails,snippet", mine=True, maxResults=1
    ).execute().get("items", [])
    if not channels:
        return "No YouTube channel was returned for this Google account."
    channel = channels[0]
    uploads_id = ((channel.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not uploads_id:
        return "The YouTube channel did not expose an uploads playlist."
    items = api.playlistItems().list(
        part="snippet,contentDetails", playlistId=uploads_id, maxResults=10
    ).execute().get("items", [])
    if not items:
        return f"No recent uploads were returned for {channel.get('snippet', {}).get('title', 'this channel')}."
    lines = []
    for item in items:
        snippet = item.get("snippet") or {}
        video_id = (item.get("contentDetails") or {}).get("videoId") or ""
        lines.append(
            f"- {snippet.get('publishedAt', 'date unknown')} | "
            f"{snippet.get('title', 'Untitled video')} | "
            f"https://www.youtube.com/watch?v={video_id}" if video_id else
            f"- {snippet.get('publishedAt', 'date unknown')} | {snippet.get('title', 'Untitled video')}"
        )
    return f"Latest YouTube uploads for {channel.get('snippet', {}).get('title', 'channel')}:\n" + "\n".join(lines)




def _tasks_list(parameters: dict) -> str:
    api = _service("tasks")
    list_id = str(parameters.get("task_list_id") or "@default").strip()
    result = api.tasks().list(
        tasklist=list_id, maxResults=50, showCompleted=True,
        showHidden=False,
    ).execute()
    tasks = result.get("items", [])
    if not tasks:
        return "Google Tasks has no tasks in the selected list."
    lines = []
    for task in tasks:
        status = "completed" if task.get("status") == "completed" else "needs action"
        due = task.get("due", "")
        lines.append(
            f"- [{status}] {task.get('title', '(untitled)')}"
            f"{' | due ' + due if due else ''}"
            f"{' | ' + task.get('notes', '')[:180] if task.get('notes') else ''}"
            f" | task_id={task.get('id', '')}"
        )
    return "Google Tasks (up to 50):\n" + "\n".join(lines)


def _tasks_create(parameters: dict) -> str:
    from core import confirm
    title = str(parameters.get("task_title") or "").strip()
    notes = str(parameters.get("task_notes") or "").strip()
    due = str(parameters.get("task_due") or "").strip()
    list_id = str(parameters.get("task_list_id") or "@default").strip()
    if not title or len(title) > 500 or len(notes) > 8000:
        return "A Google Task needs a title of 1–500 characters; notes must be 8,000 characters or fewer."
    if due and (len(due) < 10 or due[4:5] != "-" or due[7:8] != "-"):
        return "The due date must use an RFC3339 date/time, for example 2026-12-31T00:00:00.000Z."
    pending = confirm.pending_title()
    if pending:
        return f"Another action is already awaiting confirmation ({pending}). Finish or cancel it first."
    body = {"title": title}
    if notes:
        body["notes"] = notes
    if due:
        body["due"] = due
    def _perform():
        task = _service("tasks").tasks().insert(tasklist=list_id, body=body).execute()
        return f"Created Google Task: {task.get('title', title)} (ID: {task.get('id', 'not returned')})."
    return confirm.request(
        key="google-tasks-create", title="Create Google Task",
        detail=f"Task list: {list_id}\nTitle: {title}\nNotes: {notes or '(none)'}\nDue: {due or '(not set)'}\n\nPress CONFIRM to create this task, or CANCEL.",
        run=_perform,
    )


def _tasks_complete(parameters: dict) -> str:
    from core import confirm
    task_id = str(parameters.get("task_id") or "").strip()
    list_id = str(parameters.get("task_list_id") or "@default").strip()
    if not task_id or len(task_id) > 512:
        return "A valid Google Tasks task_id is required. List tasks first to obtain its ID."
    pending = confirm.pending_title()
    if pending:
        return f"Another action is already awaiting confirmation ({pending}). Finish or cancel it first."
    def _perform():
        task = _service("tasks").tasks().patch(
            tasklist=list_id, task=task_id, body={"status": "completed"}
        ).execute()
        return f"Marked Google Task '{task.get('title', task_id)}' as completed."
    return confirm.request(
        key="google-tasks-complete", title="Complete Google Task",
        detail=f"Task list: {list_id}\nTask ID: {task_id}\nPress CONFIRM to mark it completed, or CANCEL.",
        run=_perform,
    )



def _calendar_create(parameters: dict) -> str:
    from datetime import datetime
    from core import confirm

    title = str(parameters.get("event_title") or "").strip()
    start = str(parameters.get("event_start") or "").strip()
    end = str(parameters.get("event_end") or "").strip()
    description = str(parameters.get("event_description") or "").strip()
    if not title or len(title) > 250 or len(description) > 8000:
        return "A Calendar event needs a title of 1–250 characters; description must be 8,000 characters or fewer."
    try:
        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
        if start_dt.tzinfo is None or end_dt.tzinfo is None:
            raise ValueError("timezone required")
        if end_dt <= start_dt:
            return "The event end must be later than its start."
    except Exception:
        return "Event start and end must be valid RFC3339 date-times with timezone offsets."
    pending = confirm.pending_title()
    if pending:
        return f"Another action is already awaiting confirmation ({pending}). Finish or cancel it first."
    body = {
        "summary": title,
        "start": {"dateTime": start},
        "end": {"dateTime": end},
    }
    if description:
        body["description"] = description

    def _perform():
        event = _service("calendar").events().insert(
            calendarId="primary", body=body
        ).execute()
        return f"Created Google Calendar event '{event.get('summary', title)}' (ID: {event.get('id', 'not returned')})."

    return confirm.request(
        key="google-calendar-create", title="Create Google Calendar event",
        detail=(
            f"Title: {title}\nStart: {start}\nEnd: {end}\n"
            f"Description: {description or '(none)'}\n\n"
            "Press CONFIRM to create this event, or CANCEL."
        ),
        run=_perform,
    )

def _calendar_delete(parameters: dict) -> str:
    from core import confirm

    event_id = str(parameters.get("event_id") or "").strip()
    if not event_id or len(event_id) > 512:
        return "A valid Google Calendar event_id is required. List upcoming events first to obtain its ID."
    pending = confirm.pending_title()
    if pending:
        return f"Another action is already awaiting confirmation ({pending}). Finish or cancel it first."
    event = _service("calendar").events().get(
        calendarId="primary", eventId=event_id
    ).execute()
    title = str(event.get("summary") or "(untitled event)")
    start = event.get("start", {}).get("dateTime") or event.get("start", {}).get("date", "")
    end = event.get("end", {}).get("dateTime") or event.get("end", {}).get("date", "")

    def _perform():
        _service("calendar").events().delete(
            calendarId="primary", eventId=event_id
        ).execute()
        return f"Deleted Google Calendar event '{title}' (ID: {event_id})."

    return confirm.request(
        key="google-calendar-delete", title="Delete Google Calendar event",
        detail=(
            f"Event: {title}\nStart: {start}\nEnd: {end}\nEvent ID: {event_id}\n\n"
            "Press CONFIRM to delete this event, or CANCEL."
        ),
        run=_perform,
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    try:
        if operation == "gmail_search":
            return _gmail_search(str(parameters.get("query") or ""))
        if operation == "gmail_create_draft":
            return _gmail_draft(parameters)
        if operation == "gmail_send":
            return _gmail_send(parameters)
        if operation == "calendar_upcoming":
            return _calendar_upcoming()
        if operation == "calendar_create":
            return _calendar_create(parameters)
        if operation == "calendar_delete":
            return _calendar_delete(parameters)
        if operation == "drive_search":
            return _drive_search(str(parameters.get("query") or ""))
        if operation == "sheets_read":
            return _sheets_read(parameters)
        if operation == "sheets_write":
            return _sheets_write(parameters)
        if operation == "youtube_channel":
            return _youtube_channel()
        if operation == "youtube_latest_uploads":
            return _youtube_latest_uploads()
        if operation == "tasks_list":
            return _tasks_list(parameters)
        if operation == "tasks_create":
            return _tasks_create(parameters)
        if operation == "tasks_complete":
            return _tasks_complete(parameters)
        return "Unknown Google Workspace operation."
    except Exception as exc:
        return f"Google Workspace could not complete {operation}: {exc}"
