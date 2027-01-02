"""Telegram Bot API connector.

Uses a bot token created by the user with Telegram's official BotFather.
Tokens are stored with Windows DPAPI. Sending messages is always gated by
core.confirm so the user approves the exact chat ID and message on the HUD.
This is a bot integration, not a claim of controlling a personal Telegram
account or reading its private chats.
"""
from __future__ import annotations

import requests

_API = "https://api.telegram.org"


PLUGIN = {
    "name": "telegram",
    "description": (
        "Connect to a Telegram bot created by the user. Can verify the bot, "
        "read recent updates delivered to that bot, and send a bot message only "
        "after the user's explicit on-screen confirmation. This is not a personal "
        "Telegram account connector."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["get_bot", "get_updates", "send_message"],
                "description": "Telegram bot operation.",
            },
            "chat_id": {"type": "STRING", "description": "Telegram chat ID from a bot update."},
            "text": {"type": "STRING", "description": "Exact message text to send after confirmation."},
            "limit": {"type": "INTEGER", "description": "Maximum recent updates to show, from 1 to 20."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "telegram",
    "title": "Telegram bot connection",
    "fields": [
        {
            "key": "bot_token",
            "label": "Telegram bot token from BotFather",
            "type": "password",
            "secure": True,
            "placeholder": "Enter once; stored encrypted on this Windows account",
        },
    ],
    "action": {"label": "CONNECT / TEST TELEGRAM BOT", "run": None},
}


def _token() -> str:
    from plugins._secure_store import load_secret
    token = load_secret("telegram_bot_token")
    if not token:
        raise RuntimeError("Telegram bot is not connected. Open Plugins Hub → Plugin Settings.")
    return token


def _api(method: str, payload: dict | None = None):
    if method not in {"getMe", "getUpdates", "sendMessage"}:
        raise ValueError("Unsupported Telegram API method.")
    token = _token()
    try:
        response = requests.post(
            f"{_API}/bot{token}/{method}",
            json=payload or {},
            timeout=(8, 25),
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(str(data.get("description") or "Telegram API rejected the request."))
        return data.get("result")
    except Exception as exc:
        # Telegram's token is part of the API URL; never echo it into JARVIS logs.
        raise RuntimeError(str(exc).replace(token, "[redacted]")) from exc

def _connect(settings: dict):
    token = str(settings.get("bot_token") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        if not token:
            token = load_secret("telegram_bot_token") or ""
        if not token:
            return False, "Create a Telegram bot with BotFather and enter its token."
        # Validate before persisting the credential.
        response = requests.post(
            f"{_API}/bot{token}/getMe", timeout=(8, 20)
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            return False, str(data.get("description") or "Telegram rejected this bot token.")
        save_secret("telegram_bot_token", token)
        bot = data.get("result") or {}
        return True, f"Connected to Telegram bot @{bot.get('username', 'unknown')}."
    except Exception as exc:
        safe_error = str(exc).replace(token, "[redacted]") if token else str(exc)
        return False, f"Telegram connection failed: {safe_error}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _updates(limit: int) -> str:
    limit = max(1, min(int(limit), 20))
    from plugins._secure_store import load_secret, save_secret
    payload = {"limit": limit, "timeout": 0, "allowed_updates": ["message"]}
    saved_offset = load_secret("telegram_update_offset")
    try:
        if saved_offset is not None and str(saved_offset).isdigit():
            payload["offset"] = max(0, int(saved_offset))
    except (TypeError, ValueError):
        pass
    rows = _api("getUpdates", payload)
    if not rows:
        return "No new Telegram bot updates are waiting."
    output = []
    update_ids = []
    for row in rows[-limit:]:
        if isinstance(row, dict) and isinstance(row.get("update_id"), int):
            update_ids.append(row["update_id"])
        msg = row.get("message") or {}
        chat = msg.get("chat") or {}
        sender = msg.get("from") or {}
        text = str(msg.get("text") or msg.get("caption") or "[non-text message]")
        output.append(
            f"- Chat ID: {chat.get('id')} | "
            f"From: {sender.get('username') or sender.get('first_name') or 'unknown'} | "
            f"Message: {text[:500]}"
        )
    if update_ids:
        # Telegram confirms older updates on the next request whose offset is
        # greater than their update_id. Persist that cursor to avoid replaying
        # the same inbox messages every time JARVIS checks.
        save_secret("telegram_update_offset", str(max(update_ids) + 1))
    return "Recent Telegram bot updates:\n" + "\n".join(output)


def _send_after_confirmation(chat_id: str, text: str, player=None) -> str:
    from core import confirm
    if confirm.pending_title():
        return "Another action is awaiting confirmation. Resolve it before sending a Telegram message."
    if not chat_id or len(chat_id) > 64 or any(c.isspace() for c in chat_id):
        return "Provide a valid Telegram chat ID from a bot update."
    if not text or len(text) > 4096:
        return "Telegram message text must contain 1 to 4096 characters."

    def send():
        result = _api("sendMessage", {"chat_id": chat_id, "text": text})
        message_id = (result or {}).get("message_id")
        return f"Telegram accepted the message for chat {chat_id} (message ID {message_id})."

    def report(result: str):
        if player and hasattr(player, "write_log"):
            try:
                player.write_log(f"[telegram] {result}")
            except Exception:
                pass

    return confirm.request(
        key="telegram_send_message",
        title=f"Send Telegram bot message to chat {chat_id}?",
        detail=f"Chat ID: {chat_id}\n\nExact message to send:\n{text}",
        run=send,
        report=report,
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    try:
        if operation == "get_bot":
            bot = _api("getMe")
            return f"Connected Telegram bot: @{bot.get('username', 'unknown')} (ID {bot.get('id')})."
        if operation == "get_updates":
            return _updates(parameters.get("limit", 10))
        if operation == "send_message":
            return _send_after_confirmation(
                str(parameters.get("chat_id") or "").strip(),
                str(parameters.get("text") or "").strip(),
                player=player,
            )
        return "Unknown Telegram operation."
    except Exception as exc:
        return f"Telegram operation failed: {exc}"
