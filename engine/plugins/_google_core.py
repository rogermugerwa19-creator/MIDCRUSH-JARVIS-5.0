"""Shared Google Workspace OAuth and API helpers for JARVIS plugins.

OAuth client files stay in the local config directory (and are gitignored).
Refresh tokens are protected with core.secretstore before they are saved.
"""
from __future__ import annotations

import base64
import json
import threading
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

NAMESPACE = "google_workspace"
TOKEN_KEY = "oauth_token_encrypted"
_TOKEN_SECRET_NAME = "google_workspace_oauth_token"
_DEFAULT_CLIENT_FILE = "config/client_secret.json"
SCOPES = (
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar.events",
)

_AUTH_LOCK = threading.Lock()
_AUTH_RUNNING = False


def _settings(overrides: dict | None = None) -> dict:
    try:
        from memory.config_manager import get_plugin_config
        values = get_plugin_config(NAMESPACE)
    except Exception:
        values = {}
    if isinstance(overrides, dict):
        values.update(overrides)
    return values


def _client_file(settings: dict | None = None) -> Path:
    from core.paths import app_dir

    raw = str((settings or {}).get("client_secret_file") or _DEFAULT_CLIENT_FILE).strip()
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = app_dir() / path
    return path


def _save_credentials(credentials) -> None:
    from core import secretstore
    from memory.config_manager import save_plugin_config

    if not secretstore.available():
        raise RuntimeError(
            "secure local token storage is unavailable on this computer; "
            "Google sign-in was not saved"
        )
    stored = secretstore.protect(credentials.to_json(), _TOKEN_SECRET_NAME)
    if not secretstore.is_protected(stored):
        raise RuntimeError("the Google refresh token could not be protected")
    save_plugin_config(NAMESPACE, {TOKEN_KEY: stored})


def _load_credentials(settings: dict | None = None):
    """Return (credentials, error). Never starts a browser or asks for consent."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from core import secretstore
        cfg = _settings(settings)
        stored = str(cfg.get(TOKEN_KEY) or "")
        if not stored:
            return None, "Google Workspace is not authorized yet; use action=authorize."
        token_json = secretstore.reveal(stored, _TOKEN_SECRET_NAME)
        if not token_json:
            return None, (
                "The saved Google token cannot be opened on this Windows account. "
                "Authorize Google Workspace again."
            )
        info = json.loads(token_json)
        credentials = Credentials.from_authorized_user_info(info, list(SCOPES))
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            _save_credentials(credentials)
        if not credentials.valid:
            return None, "The Google session expired; use action=authorize again."
        return credentials, ""
    except ImportError as exc:
        return None, (
            f"Google libraries are missing ({exc}). Install requirements.txt "
            "or run pip install google-api-python-client google-auth-oauthlib."
        )
    except Exception as exc:
        return None, f"Google authorization could not be loaded: {type(exc).__name__}: {exc}"


def _service(api: str, version: str, settings: dict | None = None):
    credentials, error = _load_credentials(settings)
    if credentials is None:
        return None, error
    try:
        from googleapiclient.discovery import build
        return build(api, version, credentials=credentials, cache_discovery=False), ""
    except ImportError as exc:
        return None, f"Google API client is missing: {exc}"
    except Exception as exc:
        return None, f"Could not connect to Google {api}: {type(exc).__name__}: {exc}"


def _notify(player, message: str) -> None:
    if player is None:
        return
    try:
        player.write_log(f"[Google Workspace] {message}")
    except Exception:
        pass


def _authorization_worker(settings: dict, player=None) -> None:
    global _AUTH_RUNNING
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow

        client_file = _client_file(settings)
        if not client_file.is_file():
            raise FileNotFoundError(
                f"OAuth client file was not found: {client_file}. "
                "Save your Google Desktop OAuth JSON as config/client_secret.json."
            )

        flow = InstalledAppFlow.from_client_secrets_file(str(client_file), list(SCOPES))
        credentials = flow.run_local_server(
            port=0,
            open_browser=True,
            access_type="offline",
            prompt="consent",
            success_message=(
                "Google Workspace is connected. You can close this browser tab "
                "and return to JARVIS."
            ),
        )
        _save_credentials(credentials)
        _notify(player, "Google Workspace authorization completed and the token was protected locally.")
    except Exception as exc:
        _notify(player, f"Google authorization failed: {type(exc).__name__}: {str(exc)[:220]}")
    finally:
        with _AUTH_LOCK:
            _AUTH_RUNNING = False


def start_authorization(player=None, settings: dict | None = None) -> str:
    """Start the installed-app OAuth callback on a worker thread."""
    global _AUTH_RUNNING
    cfg = _settings(settings)
    client_file = _client_file(cfg)
    if not client_file.is_file():
        return (
            "Google sign-in is not started. First save a Google Desktop OAuth "
            "client JSON file as config/client_secret.json (or set its path in "
            "Plugins → Google Workspace settings)."
        )

    with _AUTH_LOCK:
        if _AUTH_RUNNING:
            return "Google sign-in is already running in the browser."
        _AUTH_RUNNING = True

    worker = threading.Thread(
        target=_authorization_worker,
        args=(cfg, player),
        daemon=True,
        name="google-workspace-oauth",
    )
    worker.start()
    return (
        "Google sign-in has been opened in your browser. Complete the consent "
        "step, return to JARVIS, and retry the Gmail or Calendar command."
    )


def check_connection(settings: dict | None = None) -> tuple[bool, str]:
    """Used by the plugin settings panel's TEST button."""
    service, error = _service("gmail", "v1", settings)
    if service is None:
        return False, error
    try:
        profile = service.users().getProfile(userId="me").execute()
        email = str(profile.get("emailAddress") or "Google account")
        cal, cal_error = _service("calendar", "v3", settings)
        if cal is None:
            return False, f"Gmail is connected as {email}, but Calendar is not: {cal_error}"
        now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        cal.events().list(
            calendarId=str(_settings(settings).get("calendar_id") or "primary"),
            timeMin=now,
            maxResults=1,
            singleEvents=True,
            orderBy="startTime",
        ).execute()
        return True, f"Connected to Google Workspace as {email}."
    except Exception as exc:
        return False, f"Google connection test failed: {type(exc).__name__}: {exc}"


def _gmail(settings: dict | None = None):
    return _service("gmail", "v1", settings)


def _calendar(settings: dict | None = None):
    return _service("calendar", "v3", settings)


def search_gmail(query: str, max_results: int = 8,
                 settings: dict | None = None) -> str:
    from core import outcome

    query = str(query or "").strip()
    if not query:
        return outcome.failed("gmail_control", "a Gmail search query is required")
    service, error = _gmail(settings)
    if service is None:
        return outcome.failed("gmail_control", error)
    try:
        count = max(1, min(15, int(max_results or 8)))
        response = service.users().messages().list(
            userId="me", q=query, maxResults=count
        ).execute()
        messages = response.get("messages") or []
        if not messages:
            return "No Gmail messages matched that search."
        lines = []
        for item in messages:
            message = service.users().messages().get(
                userId="me",
                id=item["id"],
                format="metadata",
                metadataHeaders=["Subject", "From", "Date"],
            ).execute()
            headers = {
                str(h.get("name", "")).lower(): str(h.get("value", ""))
                for h in (message.get("payload") or {}).get("headers", [])
            }
            lines.append(
                f"Subject: {headers.get('subject', '(no subject)')}\n"
                f"From: {headers.get('from', '(unknown sender)')}\n"
                f"Date: {headers.get('date', '(unknown date)')}\n"
                f"Preview: {str(message.get('snippet') or '')[:220]}\n"
                f"Message ID: {item.get('id', '')}"
            )
        return outcome.untrusted("gmail-results", "\n\n".join(lines))
    except Exception as exc:
        return outcome.failed(
            "gmail_control",
            f"Gmail search failed: {type(exc).__name__}: {exc}",
            query=query,
        )


def _encoded_email(to: str, subject: str, body: str) -> str:
    email = EmailMessage()
    email["To"] = to
    email["Subject"] = subject
    email.set_content(body)
    return base64.urlsafe_b64encode(email.as_bytes()).decode("ascii")


def create_gmail_draft(to: str, subject: str, body: str,
                       settings: dict | None = None) -> str:
    from core import outcome

    to, subject, body = str(to or "").strip(), str(subject or "").strip(), str(body or "")
    if not to or not subject or not body.strip():
        return outcome.failed(
            "gmail_control", "recipient, subject, and message body are all required"
        )
    service, error = _gmail(settings)
    if service is None:
        return outcome.failed("gmail_control", error)
    try:
        raw = _encoded_email(to, subject, body)
        result = service.users().drafts().create(
            userId="me", body={"message": {"raw": raw}}
        ).execute()
        return outcome.done(
            "gmail_control",
            result="draft_created",
            to=to,
            draft_id=str(result.get("id") or ""),
        )
    except Exception as exc:
        return outcome.failed(
            "gmail_control",
            f"Gmail draft could not be created: {type(exc).__name__}: {exc}",
            to=to,
        )


def request_gmail_send(player, to: str, subject: str, body: str,
                       settings: dict | None = None) -> str:
    """Sending requires a real HUD confirmation; a model parameter cannot bypass it."""
    from core import confirm, outcome

    to, subject, body = str(to or "").strip(), str(subject or "").strip(), str(body or "")
    if not to or not subject or not body.strip():
        return outcome.failed(
            "gmail_control", "recipient, subject, and message body are all required"
        )
    if confirm.pending_title():
        return outcome.failed(
            "gmail_control",
            f"another confirmation is already pending: {confirm.pending_title()}",
        )

    def send():
        service, error = _gmail(settings)
        if service is None:
            return outcome.failed("gmail_control", error, to=to)
        try:
            result = service.users().messages().send(
                userId="me",
                body={"raw": _encoded_email(to, subject, body)},
            ).execute()
            return outcome.done(
                "gmail_control",
                result="sent",
                to=to,
                message_id=str(result.get("id") or ""),
            )
        except Exception as exc:
            return outcome.failed(
                "gmail_control",
                f"Gmail send failed: {type(exc).__name__}: {exc}",
                to=to,
            )

    return confirm.request(
        "google_gmail_send",
        f"Send email to {to}",
        f"Subject: {subject}\nThis email will be sent from the connected Google account.",
        run=send,
        report=lambda result: _notify(player, result),
    )


def list_calendar_events(max_results: int = 8,
                         settings: dict | None = None) -> str:
    from core import outcome

    service, error = _calendar(settings)
    if service is None:
        return outcome.failed("calendar_control", error)
    try:
        cfg = _settings(settings)
        calendar_id = str(cfg.get("calendar_id") or "primary")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        count = max(1, min(15, int(max_results or 8)))
        response = service.events().list(
            calendarId=calendar_id,
            timeMin=now,
            maxResults=count,
            singleEvents=True,
            orderBy="startTime",
        ).execute()
        events = response.get("items") or []
        if not events:
            return "No upcoming Google Calendar events were found."
        lines = []
        for event in events:
            start_obj = event.get("start") or {}
            start = start_obj.get("dateTime") or start_obj.get("date") or "unscheduled"
            lines.append(
                f"Title: {str(event.get('summary') or '(untitled)')[:160]}\n"
                f"Start: {start}\n"
                f"Location: {str(event.get('location') or '')[:120]}\n"
                f"Event ID: {event.get('id', '')}"
            )
        return outcome.untrusted("calendar-events", "\n\n".join(lines))
    except Exception as exc:
        return outcome.failed(
            "calendar_control",
            f"Calendar could not be read: {type(exc).__name__}: {exc}",
        )


def request_calendar_create(player, summary: str, start: str, end: str,
                            timezone_name: str = "Africa/Kampala",
                            location: str = "", description: str = "",
                            settings: dict | None = None) -> str:
    from core import confirm, outcome

    summary = str(summary or "").strip()
    start = str(start or "").strip()
    end = str(end or "").strip()
    timezone_name = str(timezone_name or "Africa/Kampala").strip()
    if not summary or not start or not end:
        return outcome.failed(
            "calendar_control", "event title, start time, and end time are required"
        )
    try:
        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
        if start_dt.tzinfo and end_dt.tzinfo:
            valid_range = end_dt > start_dt
        elif not start_dt.tzinfo and not end_dt.tzinfo:
            valid_range = end_dt > start_dt
        else:
            valid_range = False
        if not valid_range:
            return outcome.failed(
                "calendar_control",
                "the end must be after the start, and both times must use the same timezone format",
            )
    except ValueError:
        return outcome.failed(
            "calendar_control",
            "use ISO date/time values such as 2026-12-27T09:00 or 2026-12-27T09:00:00+03:00",
        )
    if confirm.pending_title():
        return outcome.failed(
            "calendar_control",
            f"another confirmation is already pending: {confirm.pending_title()}",
        )

    def create():
        service, error = _calendar(settings)
        if service is None:
            return outcome.failed("calendar_control", error)
        try:
            body: dict[str, Any] = {
                "summary": summary,
                "start": {"dateTime": start, "timeZone": timezone_name},
                "end": {"dateTime": end, "timeZone": timezone_name},
            }
            if location.strip():
                body["location"] = location.strip()
            if description.strip():
                body["description"] = description.strip()
            calendar_id = str(_settings(settings).get("calendar_id") or "primary")
            result = service.events().insert(
                calendarId=calendar_id, body=body
            ).execute()
            return outcome.done(
                "calendar_control",
                result="event_created",
                title=summary,
                event_id=str(result.get("id") or ""),
            )
        except Exception as exc:
            return outcome.failed(
                "calendar_control",
                f"Calendar event could not be created: {type(exc).__name__}: {exc}",
                title=summary,
            )

    return confirm.request(
        "google_calendar_create",
        f"Create Calendar event: {summary}",
        f"Start: {start}\nEnd: {end}\nTime zone: {timezone_name}\n"
        f"Location: {location or 'not set'}",
        run=create,
        report=lambda result: _notify(player, result),
    )


def request_calendar_delete(player, event_id: str,
                            settings: dict | None = None) -> str:
    from core import confirm, outcome

    event_id = str(event_id or "").strip()
    if not event_id:
        return outcome.failed("calendar_control", "a Calendar event ID is required")
    if confirm.pending_title():
        return outcome.failed(
            "calendar_control",
            f"another confirmation is already pending: {confirm.pending_title()}",
        )

    def delete():
        service, error = _calendar(settings)
        if service is None:
            return outcome.failed("calendar_control", error, event_id=event_id)
        try:
            calendar_id = str(_settings(settings).get("calendar_id") or "primary")
            service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
            return outcome.done(
                "calendar_control", result="event_deleted", event_id=event_id
            )
        except Exception as exc:
            return outcome.failed(
                "calendar_control",
                f"Calendar event could not be deleted: {type(exc).__name__}: {exc}",
                event_id=event_id,
            )

    return confirm.request(
        "google_calendar_delete",
        "Delete Google Calendar event",
        f"Delete event ID {event_id}? This removes it from the selected calendar.",
        run=delete,
        report=lambda result: _notify(player, result),
    )
