"""Discord bot connector.

Uses a bot created in the Discord Developer Portal. Bot tokens are stored with
Windows DPAPI. Reading is limited to channels the bot can access; sending
requires the user's explicit JARVIS HUD confirmation.
"""
from __future__ import annotations

import requests

_API = "https://discord.com/api/v10"


PLUGIN = {
    "name": "discord",
    "description": (
        "Connect to a Discord bot created by the user. Can verify the bot, list "
        "channels in a specified server, read recent messages from an accessible "
        "channel, and send a message only after explicit on-screen confirmation. "
        "This is a bot integration, not a personal Discord account connector."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["get_bot", "list_channels", "read_messages", "send_message"],
                "description": "Discord bot operation.",
            },
            "guild_id": {"type": "STRING", "description": "Discord server ID."},
            "channel_id": {"type": "STRING", "description": "Discord text channel ID."},
            "text": {"type": "STRING", "description": "Exact message to send after confirmation."},
            "limit": {"type": "INTEGER", "description": "Number of recent messages to read, 1 to 20."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "discord",
    "title": "Discord bot connection",
    "fields": [
        {
            "key": "bot_token",
            "label": "Discord bot token",
            "type": "password",
            "secure": True,
            "placeholder": "Enter once; stored encrypted on this Windows account",
        },
    ],
    "action": {"label": "CONNECT / TEST DISCORD BOT", "run": None},
}


def _token() -> str:
    from plugins._secure_store import load_secret
    token = load_secret("discord_bot_token")
    if not token:
        raise RuntimeError("Discord bot is not connected. Open Plugins Hub → Plugin Settings.")
    return token


def _request(method: str, path: str, payload: dict | None = None, params: dict | None = None):
    if method not in {"GET", "POST"}:
        raise ValueError("Unsupported Discord API method.")
    token = _token()
    try:
        response = requests.request(
            method,
            f"{_API}{path}",
            headers={
                "Authorization": f"Bot {token}",
                "Content-Type": "application/json",
                "User-Agent": "MIDCRUSH-JARVIS/1.0",
            },
            json=payload,
            params=params,
            timeout=(8, 25),
        )
        if response.status_code == 401:
            raise RuntimeError("Discord rejected the bot token.")
        if response.status_code == 403:
            raise RuntimeError("Discord denied access. Check the bot's server and channel permissions.")
        response.raise_for_status()
        return response.json() if response.content else {}
    except Exception as exc:
        raise RuntimeError(str(exc).replace(token, "[redacted]")) from exc


def _connect(settings: dict):
    token = str(settings.get("bot_token") or "").strip()
    try:
        from plugins._secure_store import load_secret, save_secret
        if not token:
            token = load_secret("discord_bot_token") or ""
        if not token:
            return False, "Create a Discord application and bot in the Developer Portal, then enter its bot token."
        # Validate the token before saving it.
        response = requests.get(
            f"{_API}/users/@me",
            headers={"Authorization": f"Bot {token}", "User-Agent": "MIDCRUSH-JARVIS/1.0"},
            timeout=(8, 20),
        )
        if response.status_code == 401:
            return False, "Discord rejected this bot token."
        response.raise_for_status()
        bot = response.json()
        if not bot.get("bot"):
            return False, "The credential is not recognised as a Discord bot token."
        save_secret("discord_bot_token", token)
        return True, f"Connected to Discord bot {bot.get('username', 'unknown')}."
    except Exception as exc:
        safe_error = str(exc).replace(token, "[redacted]") if token else str(exc)
        return False, f"Discord connection failed: {safe_error}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _identifier(value: str, label: str) -> str:
    value = str(value or "").strip()
    if not value.isdigit() or len(value) > 24:
        raise ValueError(f"Provide a valid Discord {label} ID.")
    return value


def _list_channels(guild_id: str) -> str:
    guild_id = _identifier(guild_id, "server")
    rows = _request("GET", f"/guilds/{guild_id}/channels")
    channels = [
        row for row in rows
        if row.get("type") in (0, 5) and row.get("name")
    ]
    if not channels:
        return "No accessible text or announcement channels were found for that server."
    return "Accessible Discord channels:\n" + "\n".join(
        f"- {row.get('name')} | channel ID: {row.get('id')}"
        for row in channels[:50]
    )


def _read_messages(channel_id: str, limit: int) -> str:
    channel_id = _identifier(channel_id, "channel")
    limit = max(1, min(int(limit), 20))
    rows = _request("GET", f"/channels/{channel_id}/messages", params={"limit": limit})
    if not rows:
        return "No messages were returned, or the bot cannot read message history in this channel."
    return "Recent Discord channel messages:\n" + "\n".join(
        f"- {row.get('author', {}).get('username', 'unknown')}: "
        f"{str(row.get('content') or '[non-text message]')[:500]}"
        for row in reversed(rows)
    )


def _send_after_confirmation(channel_id: str, text: str, player=None) -> str:
    from core import confirm
    if confirm.pending_title():
        return "Another action is awaiting confirmation. Resolve it before sending a Discord message."
    channel_id = _identifier(channel_id, "channel")
    text = str(text or "").strip()
    if not text or len(text) > 2000:
        return "Discord message text must contain 1 to 2000 characters."

    def send():
        result = _request("POST", f"/channels/{channel_id}/messages", {"content": text})
        return f"Discord accepted the message in channel {channel_id} (message ID {result.get('id')})."

    def report(result: str):
        if player and hasattr(player, "write_log"):
            try:
                player.write_log(f"[discord] {result}")
            except Exception:
                pass

    return confirm.request(
        key="discord_send_message",
        title=f"Send Discord message to channel {channel_id}?",
        detail=f"Channel ID: {channel_id}\n\nExact message to send:\n{text}",
        run=send,
        report=report,
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip()
    try:
        if operation == "get_bot":
            bot = _request("GET", "/users/@me")
            return f"Connected Discord bot: {bot.get('username')} (ID {bot.get('id')})."
        if operation == "list_channels":
            return _list_channels(parameters.get("guild_id"))
        if operation == "read_messages":
            return _read_messages(parameters.get("channel_id"), parameters.get("limit", 10))
        if operation == "send_message":
            return _send_after_confirmation(
                parameters.get("channel_id"), parameters.get("text"), player=player
            )
        return "Unknown Discord operation."
    except Exception as exc:
        return f"Discord operation failed: {exc}"
