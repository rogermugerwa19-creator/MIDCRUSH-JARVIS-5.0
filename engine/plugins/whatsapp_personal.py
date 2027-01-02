"""WhatsApp Personal integration status and account-linking control.

Messaging is still performed by actions/send_message, which requires its own
explicit HUD confirmation before the dedicated WhatsApp Web driver can send.
"""
from __future__ import annotations

PLUGIN = {
    "name": "whatsapp_personal",
    "description": (
        "Check whether the user's personal WhatsApp account is linked to JARVIS "
        "through its dedicated WhatsApp Web profile. Do not use for WhatsApp "
        "Business. Actual message sending must use send_message so the user sees "
        "and approves the exact recipient and message first."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["check_link"],
                "description": "Check the linked WhatsApp Personal session.",
            },
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "whatsapp_personal",
    "title": "WhatsApp Personal",
    "fields": [],
    "action": {"label": "CONNECT / LINK WHATSAPP PERSONAL", "run": None},
}


def _connect(_settings: dict):
    transport = None
    try:
        from plugins import _whatsapp_core as wa
        transport, why = wa.get()
        if transport is None:
            return False, why
        ok, message = transport.wait_for_session(timeout=150)
        return ok, message
    except Exception as exc:
        return False, f"WhatsApp Personal connection failed: {exc}"
    finally:
        if transport is not None:
            try:
                transport.close()
            except Exception:
                pass


PLUGIN_SETTINGS["action"]["run"] = _connect


def run(parameters: dict, player=None, session_memory=None) -> str:
    if str(parameters.get("operation") or "") != "check_link":
        return "Unknown WhatsApp Personal operation."
    transport = None
    try:
        from plugins import _whatsapp_core as wa
        transport, why = wa.get()
        if transport is None:
            return f"WhatsApp Personal is unavailable: {why}"
        ok, message = transport.session_status()
        if ok is True:
            return message
        if ok is False:
            return "WhatsApp Personal is not currently linked. " + message
        return "WhatsApp Personal link status is unverified. " + message
    except Exception as exc:
        return f"WhatsApp Personal status could not be checked: {exc}"
    finally:
        if transport is not None:
            try:
                transport.close()
            except Exception:
                pass
