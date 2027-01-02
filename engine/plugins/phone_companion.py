"""Phone companion connector for a user's separately deployed JARVIS Cloud body.

The pairing code is a bearer credential and is stored only with Windows DPAPI.
The link uses the certificate fingerprint carried in that code; never disable
certificate pinning or accept a replacement certificate silently.
"""
from __future__ import annotations

PLUGIN = {
    "name": "phone_companion",
    "description": (
        "Connect to the user's optional JARVIS Cloud companion. Check whether "
        "the cloud body and desktop are online, inspect recent background jobs, "
        "list or schedule reminders, and request a phone briefing. Requires a "
        "separately deployed JARVIS Cloud server and its pairing code. It does "
        "not install a mobile app or control the phone itself."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["status", "jobs", "schedule_list", "schedule_reminder", "briefing"],
            },
            "reminder": {"type": "STRING", "description": "Reminder text."},
            "date": {"type": "STRING", "description": "Reminder date in YYYY-MM-DD format."},
            "time": {"type": "STRING", "description": "Reminder time in 24-hour HH:MM local time."},
        },
        "required": ["operation"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "phone_companion",
    "title": "JARVIS Phone Companion",
    "fields": [{
        "key": "pair_code",
        "label": "JARVIS Cloud pairing code",
        "type": "password",
        "secure": True,
        "placeholder": "Paste the complete jarvis-cloud:// pairing code",
    }],
    "action": {"label": "CONNECT / TEST PHONE COMPANION", "run": None},
}


def _client():
    from plugins._secure_store import load_secret
    code = load_secret("phone_companion_pair_code")
    if not code:
        raise RuntimeError(
            "Phone Companion is not paired. Deploy JARVIS Cloud and paste its "
            "complete pairing code in Plugins Hub → Plugin Settings."
        )
    from core.cloud import Client
    return Client.from_code(code)


def _connect(settings: dict):
    from plugins._secure_store import load_secret, save_secret
    code = str((settings or {}).get("pair_code") or "").strip()
    if not code:
        code = load_secret("phone_companion_pair_code") or ""
    if not code:
        return False, "Paste the complete JARVIS Cloud pairing code first."
    try:
        from core.cloud import Client
        client = Client.from_code(code)
        hello = client.request("POST", "hello", {})
        if not isinstance(hello, dict) or hello.get("server") != "jarvis-cloud":
            return False, "The endpoint responded, but it is not a JARVIS Cloud server."
        # Save only after the pinned-TLS handshake and server identity check pass.
        save_secret("phone_companion_pair_code", code)
        name = str(hello.get("name") or "JARVIS")
        return True, f"Securely connected to {name} Cloud. Pairing verified."
    except Exception as exc:
        return False, f"Phone Companion connection failed: {type(exc).__name__}: {exc}"


PLUGIN_SETTINGS["action"]["run"] = _connect


def _request(route: str, payload: dict | None = None) -> dict:
    return _client().request("POST", route, payload or {})


def run(parameters: dict, player=None, session_memory=None) -> str:
    args = dict(parameters or {})
    operation = str(args.get("operation") or "").strip().lower()
    try:
        if operation == "status":
            hello = _request("hello")
            diag = _request("diag")
            desktop = diag.get("desktop") or {}
            return (
                f"JARVIS Cloud: connected ({hello.get('name') or 'JARVIS'}).\n"
                f"Desktop online: {'yes' if hello.get('desktop_online') else 'no'}.\n"
                f"Telegram relay configured: {'yes' if hello.get('telegram_configured') else 'no'}.\n"
                f"Background jobs running: {diag.get('jobs_running', 0)}.\n"
                f"Desktop details: {desktop if desktop else 'not currently reported'}"
            )
        if operation == "jobs":
            data = _request("jobs")
            rows = data.get("jobs") or []
            if not rows:
                return "No recent phone-companion background jobs were returned."
            return "Recent JARVIS Cloud jobs:\n" + "\n".join(
                f"- {row.get('id', '?')} [{row.get('status', 'unknown')}] "
                f"{row.get('title') or row.get('task') or 'Untitled task'}"
                for row in rows[:20]
            )
        if operation == "schedule_list":
            data = _request("schedule", {"action": "list"})
            return str(data.get("result") or "Nothing is scheduled.")
        if operation == "schedule_reminder":
            reminder = str(args.get("reminder") or "").strip()
            date = str(args.get("date") or "").strip()
            clock = str(args.get("time") or "").strip()
            if not reminder or len(reminder) > 500:
                return "Provide a reminder between 1 and 500 characters."
            import datetime
            try:
                target = datetime.datetime.strptime(f"{date} {clock}", "%Y-%m-%d %H:%M")
            except ValueError:
                return "Use date YYYY-MM-DD and time HH:MM (24-hour local time)."
            if target <= datetime.datetime.now():
                return "That reminder time has already passed on this computer."
            offset = datetime.datetime.now().astimezone().utcoffset()
            offset_minutes = int(offset.total_seconds() // 60) if offset else 0
            from core import confirm
            if confirm.pending_title():
                return "Another action is already awaiting confirmation. Resolve it before scheduling a phone reminder."

            def schedule():
                data = _request("schedule", {
                    "action": "add", "reminder": reminder,
                    "at": f"{date} {clock}", "tz_offset_min": offset_minutes,
                })
                return str(data.get("result") or "The cloud server returned no scheduling result.")

            return confirm.request(
                key="phone_companion_schedule_reminder",
                title="Schedule phone reminder?",
                detail=(
                    f"Reminder: {reminder}\nDate: {date}\nTime: {clock} (local computer time)\n"
                    f"UTC offset: {offset_minutes:+d} minutes\n\n"
                    "Press CONFIRM to add this reminder to JARVIS Cloud, or CANCEL."
                ),
                run=schedule,
            )
        if operation == "briefing":
            data = _request("briefing", {"action": "now"})
            return "Phone briefing requested from JARVIS Cloud." if data.get("ok") else str(data)
        return "Unknown Phone Companion operation."
    except Exception as exc:
        return f"Phone Companion could not complete {operation or 'the request'}: {type(exc).__name__}: {exc}"
