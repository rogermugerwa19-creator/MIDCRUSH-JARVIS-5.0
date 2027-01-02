# JARVIS Phone Companion setup

The Phone Companion plugin connects the Windows app to an optional, separately
deployed JARVIS Cloud server. It is not a standalone Android APK and it does not
directly control Android settings or applications.

## What it provides

- Check whether the cloud service is reachable and whether the Windows desktop
  last reported online.
- Read recent cloud background-job status.
- List reminders and scheduled tasks stored by the cloud service.
- Add a one-time reminder using the Windows computer's local time zone.
- Request a briefing through the cloud service's configured phone delivery.

The existing cloud service uses Telegram for phone delivery. A Telegram bot and
an approved Telegram chat are therefore needed for messages to reach a phone.
Telegram's separate bot connector in the desktop app is not the same thing as
the cloud service's Telegram relay.

## Prerequisites

1. A Linux VPS or other always-on Linux server that you control.
2. The JARVIS project deployed to that server using the documented
   `python -m core.cloud deploy user@server` workflow.
3. The cloud service configured with its own model key and Telegram bot.
4. The complete pairing code printed by the cloud server.

Do not post or share the pairing code. It contains the secret used to authenticate
the desktop to the cloud server.

## Pair the Windows app

1. Open JARVIS → Plugins Hub → Plugin Settings.
2. Find **JARVIS Phone Companion**.
3. Paste the entire `jarvis-cloud://...` pairing code into the pairing-code field.
4. Press **CONNECT / TEST PHONE COMPANION**.
5. The connector verifies the pinned TLS certificate and server identity before
   saving the pairing code with Windows DPAPI.

If verification fails, no new pairing code is saved. Check the host, port,
server firewall and the code printed by the server. Do not disable certificate
pinning to work around a mismatch.

## Available commands

- Phone companion status: `status`
- Recent background jobs: `jobs`
- List reminders: `schedule_list`
- Add a reminder: `schedule_reminder` with reminder text, date (`YYYY-MM-DD`)
  and local time (`HH:MM`, 24-hour).
- Request a phone briefing: `briefing`

## Limitations

- The server must be deployed and online. Without it, Phone Companion reports
  unavailable rather than pretending a phone is connected.
- Telegram delivery depends on the cloud server's Telegram configuration and
  the phone chat being approved there.
- The connector does not expose remote file deletion, remote shell commands,
  or unrestricted PC control from the phone.
- A successful scheduling response means the cloud server accepted the
  reminder; actual phone notification delivery depends on Telegram availability.
