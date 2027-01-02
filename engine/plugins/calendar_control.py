"""Google Calendar integration for JARVIS.

Reading is immediate. Creating and deleting events requires a user-confirmed
HUD action through core.confirm, not a model-supplied confirmation argument.
"""
from __future__ import annotations

from core import outcome
from plugins import google_workspace as google


PLUGIN = {
    "name": "calendar_control",
    "description": (
        "Use the Calendar portion of the shared Google Workspace account. "
        "Use action='list' to read upcoming events, action='create' to request a "
        "new event, and action='delete' to request removing an event by its ID. "
        "Creating and deleting events always requires the user's on-screen CONFIRM "
        "action. Event start and end must include timezone offsets, such as +03:00."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "authorize | status | list | create | delete"
            },
            "max_results": {
                "type": "INTEGER",
                "description": "Maximum upcoming events to return, 1 to 15"
            },
            "summary": {
                "type": "STRING",
                "description": "Event title"
            },
            "start": {
                "type": "STRING",
                "description": "Start date/time in ISO format, such as 2026-12-27T09:00"
            },
            "end": {
                "type": "STRING",
                "description": "End date/time in ISO format, such as 2026-12-27T10:00"
            },
            "timezone": {
                "type": "STRING",
                "description": "IANA time zone, default Africa/Kampala"
            },
            "location": {
                "type": "STRING",
                "description": "Optional event location"
            },
            "event_description": {
                "type": "STRING",
                "description": "Optional event notes"
            },
            "event_id": {
                "type": "STRING",
                "description": "Google Calendar event ID returned by action=list"
            }
        },
        "required": ["action"]
    }
}



def run(parameters: dict, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action") or "status").strip().lower()

    try:
        if action == "authorize":
            from memory.config_manager import get_plugin_config
            ok, message = google._connect(get_plugin_config("google_workspace"))
            return (
                outcome.done("calendar_control", result="connected", detail=message)
                if ok else outcome.failed("calendar_control", message)
            )

        if action == "status":
            try:
                google._load_credentials()
                ok, message = True, "Google Workspace OAuth credentials are valid."
            except Exception as exc:
                ok, message = False, str(exc)
            return (
                outcome.done("calendar_control", result="connected", detail=message)
                if ok else outcome.failed("calendar_control", message)
            )

        if action == "list":
            return google._calendar_upcoming()

        if action == "create":
            return google._calendar_create({
                "event_title": params.get("summary", ""),
                "event_start": params.get("start", ""),
                "event_end": params.get("end", ""),
                "event_description": params.get("event_description", ""),
            })

        if action == "delete":
            return google._calendar_delete({"event_id": params.get("event_id", "")})

        return outcome.failed(
            "calendar_control",
            f"unsupported action {action!r}; use authorize, status, list, create, or delete",
        )
    except Exception as exc:
        return outcome.failed(
            "calendar_control",
            f"Calendar operation failed: {type(exc).__name__}: {exc}",
        )
