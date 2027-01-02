"""Gmail compatibility tool backed by the shared Google Workspace account.

All Gmail operations use the same DPAPI-protected OAuth token and connection
settings as the Google Workspace plugin. Sending remains confirmation-gated.
"""
from __future__ import annotations

from core import outcome
from plugins import google_workspace as google


PLUGIN = {
    "name": "gmail_control",
    "description": (
        "Use the Gmail portion of the shared Google Workspace account. "
        "Use action='search' to find messages, action='draft' to save an email draft, "
        "and action='send' to request sending an email. Sending always requires "
        "the user's on-screen CONFIRM action. Use action='authorize' only when "
        "the user explicitly asks to connect or reconnect Google."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "authorize | status | search | draft | send"
            },
            "query": {
                "type": "STRING",
                "description": "Gmail search syntax, for example from:someone@example.com or subject:receipt"
            },
            "to": {
                "type": "STRING",
                "description": "Recipient email address"
            },
            "subject": {
                "type": "STRING",
                "description": "Email subject"
            },
            "body": {
                "type": "STRING",
                "description": "Email message body"
            },
            "max_results": {
                "type": "INTEGER",
                "description": "Maximum number of search results, 1 to 15"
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
                outcome.done("gmail_control", result="connected", detail=message)
                if ok else outcome.failed("gmail_control", message)
            )

        if action == "status":
            try:
                google._load_credentials()
                ok, message = True, "Google Workspace OAuth credentials are valid."
            except Exception as exc:
                ok, message = False, str(exc)
            return (
                outcome.done("gmail_control", result="connected", detail=message)
                if ok else outcome.failed("gmail_control", message)
            )

        if action == "search":
            return google._gmail_search(
                params.get("query", ""),
                max_results=params.get("max_results", 8),
            )

        if action == "draft":
            return google._gmail_draft(params)

        if action == "send":
            return google._gmail_send(params)

        return outcome.failed(
            "gmail_control",
            f"unsupported action {action!r}; use authorize, status, search, draft, or send",
        )
    except Exception as exc:
        return outcome.failed(
            "gmail_control",
            f"Gmail operation failed: {type(exc).__name__}: {exc}",
        )
