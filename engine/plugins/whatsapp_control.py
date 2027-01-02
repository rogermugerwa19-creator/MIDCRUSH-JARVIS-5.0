"""Personal WhatsApp Web plugin for JERVIS (not WhatsApp Business)."""
from __future__ import annotations

from core import outcome
from plugins import _whatsapp_core as whatsapp


PLUGIN = {
    "name": "whatsapp_control",
    "description": (
        "Control the user's own personal WhatsApp account through the official "
        "WhatsApp Web site, not WhatsApp Business. Use action='open' or 'status' "
        "to open the user's existing Chrome profile and check whether the chat list is "
        "available; the first use may require linking the user's own account "
        "with the QR code. Use action='send' to send a text message only after "
        "the exact contact and outgoing message can be verified. Never claim "
        "success unless the plugin returns status=done. Do not use this plugin "
        "to access another person's account."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "open | status | send"
            },
            "receiver": {
                "type": "STRING",
                "description": "Exact saved WhatsApp contact name or phone number"
            },
            "message": {
                "type": "STRING",
                "description": "Exact message text to send"
            },
            "confirmed": {
                "type": "BOOLEAN",
                "description": "Must be true only after the user explicitly confirms this exact message and recipient"
            }
        },
        "required": ["action"]
    }
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action") or "status").strip().lower()

    try:
        transport, reason = whatsapp.get()
        if transport is None:
            return outcome.failed(
                "whatsapp_control",
                reason or "personal WhatsApp Web is unavailable",
            )

        if action == "open":
            ready, message = transport.open_web()
            if ready is True:
                return outcome.done(
                    "whatsapp_control",
                    result="ready",
                    detail=message,
                    platform="WhatsApp Web",
                )
            if ready is None:
                return outcome.unverified(
                    "whatsapp_control",
                    message or "WhatsApp Web opened but account status is not confirmed",
                    platform="WhatsApp Web",
                )
            return outcome.failed("whatsapp_control", message, platform="WhatsApp Web")

        if action == "status":
            ready, message = transport.status()
            if ready is True:
                return outcome.done("whatsapp_control", result="ready", detail=message, platform="WhatsApp Web")
            if ready is None:
                return outcome.unverified("whatsapp_control", message, platform="WhatsApp Web")
            return outcome.failed("whatsapp_control", message, platform="WhatsApp Web")

        if action == "send":
            receiver = str(params.get("receiver") or "").strip()
            message = str(params.get("message") or "")
            if not receiver or not message.strip():
                return outcome.failed(
                    "whatsapp_control",
                    "a recipient and a non-empty message are required",
                )
            if not bool(params.get("confirmed", False)):
                return outcome.ask(
                    "whatsapp_send",
                    f"May I send this exact message to {receiver!r}: {message!r}?",
                    recipient=receiver,
                    message=message,
                )
            sent, detail = transport.send_message_to(receiver, message, confirmed=True)
            if sent is True:
                return outcome.done(
                    "whatsapp_control",
                    result="sent",
                    verified=True,
                    to=receiver,
                )
            if sent is None:
                return outcome.unverified(
                    "whatsapp_control",
                    detail or "WhatsApp could not confirm whether the message was sent; check the chat",
                    to=receiver,
                )
            return outcome.failed(
                "whatsapp_control",
                detail or "WhatsApp did not send the message",
                to=receiver,
            )

        return outcome.failed(
            "whatsapp_control",
            f"unsupported action {action!r}; use open, status, or send",
        )
    except Exception as exc:
        return outcome.failed(
            "whatsapp_control",
            f"personal WhatsApp operation failed: {type(exc).__name__}: {exc}",
        )
