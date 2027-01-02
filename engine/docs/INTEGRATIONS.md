# MIDCRUSH JERVIS integrations

This guide covers the Gmail, Google Calendar, personal WhatsApp, GitHub, and
Supabase integrations included in this repository. The integrations are optional: JERVIS can still
run without connecting any of these accounts.

## Google Workspace: Gmail and Calendar

### 1. Enable the Google APIs

In a Google Cloud project, enable both the **Gmail API** and **Google Calendar
API**. Configure the Google Auth platform consent screen and add the Google
account you will use as a test user when the app is in testing mode.

Create an OAuth 2.0 client ID with application type **Desktop app**. Download
the JSON file. If the app is configured as **External** and remains in
**Testing**, Google currently gives refresh tokens for these Gmail/Calendar
scopes a seven-day lifetime. That means you may need to authorize JERVIS again
about once a week while it remains in testing. Publishing the OAuth app for
broader use can require Google's verification process; for a personal project,
keep access limited to your own test account rather than distributing the
client to other people.

Google documents the setup and refresh-token limit in these official guides:

- [Gmail API Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python)
- [Google Calendar API Python quickstart](https://developers.google.com/workspace/calendar/api/quickstart/python)
- [OAuth refresh-token expiration and testing status](https://developers.google.com/identity/protocols/oauth2#expiration)
- [Sensitive-scope verification and personal-use exceptions](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification)

### 2. Put the client file in the local config folder

Create the `config` folder if it does not exist, then put the downloaded JSON
file at:

```text
config/client_secret.json
```

The default path is relative to the JERVIS project folder. You can change it in
**PLUGINS → Google Workspace settings** by entering another path. Do not commit
this JSON file or send it to anyone. The repository's `.gitignore` already
excludes OAuth client files and local tokens.

The existing requirements include `google-api-python-client` and
`google-auth-oauthlib`. Install the project's requirements in the same Python
environment used to run JERVIS if those packages are missing.

### 3. Authorize the account

Start JERVIS and open **PLUGINS**. The manager should list:

- `gmail_control`
- `calendar_control`
- `whatsapp_control`
- `github_control`
- `supabase_control`

Use the Google Workspace settings section's **CHECK GOOGLE CONNECTION**
button after authorization. Ask JERVIS to authorize Google Workspace; the
authorization flow opens a browser tab. Sign in to the account you intend to
connect and approve the requested Google permissions.

The scopes requested by this integration are:

- Gmail read-only access for searching messages.
- Gmail compose access for saving drafts and sending messages.
- Calendar events access for reading, creating, and deleting events.

The refresh token is protected locally using the operating system's secret
store (DPAPI on Windows) before it is written into the ignored local
`config/api_keys.json` settings file. If the token cannot be protected, the
integration refuses to save it.

### 4. Use Gmail and Calendar

Examples of supported requests:

- Search Gmail for messages from a sender or matching a subject.
- Create a Gmail draft with a recipient, subject, and body.
- Send an email after reviewing the details and pressing **CONFIRM** on the
  JERVIS confirmation banner.
- List upcoming Calendar events.
- Create a Calendar event after reviewing its title, start, end, and time zone
  and pressing **CONFIRM**.
- Delete a Calendar event by its event ID after pressing **CONFIRM**.

Calendar date/time arguments use ISO date/time strings. The default time zone
for new events is `Africa/Kampala`; pass an explicit IANA time zone when the
event belongs elsewhere.

The confirmation banner is intentional. Sending an email or changing a
calendar is an external action, so a tool call by itself must not approve it.


## GitHub (read-only)

GitHub search works with public repositories without a token. For private
repositories, create a fine-grained personal access token limited to the
repository or repositories JERVIS needs to read. Give it only:

- **Metadata: Read-only**
- **Contents: Read-only**
- **Issues: Read-only**

The plugin can search repositories, read repository metadata, list issues and
pull requests, and fetch text files. It cannot push commits, change files,
create issues, or change repository settings. Paste the token into
**PLUGINS → GitHub → Fine-grained GitHub token**. The plugin settings input
protects the token locally; leaving it blank preserves the saved token.

GitHub recommends fine-grained tokens because they can be restricted to
specific repositories and permissions. See
[Managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
and the
[permissions required for fine-grained tokens](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens).

## Supabase (read-only)

Open **PLUGINS → Supabase** and enter the Project URL and a **publishable**
key beginning with `sb_publishable_`. Older projects can use the legacy
`anon` JWT key. The plugin rejects `sb_secret_` and legacy
`service_role` keys because they bypass Row Level Security. Supabase says
publishable keys are appropriate for desktop/CLI clients, while secret keys
must remain in server-side components. See
[Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys)
and [securing the Data API](https://supabase.com/docs/guides/api/securing-your-api).

The connection test checks the public Auth settings endpoint. It does not use
the PostgREST OpenAPI root because that endpoint requires an elevated key.
To preview data, ask JERVIS to select a named table, for example
`supabase_control action=select table=movies limit=10`.

The plugin does not yet sign in through Supabase Auth. It therefore uses the
publishable/anon role and can see only rows allowed to that role by your table
grants and Row Level Security policies. It does not write, update, delete, or
enumerate every table. Enable RLS and grant only the minimum access required
for the particular table; do not store a service-role or secret key in JERVIS.

## Personal WhatsApp Web (not WhatsApp Business)

The WhatsApp sender uses the regular consumer WhatsApp Web site:
[web.whatsapp.com](https://web.whatsapp.com). It is not the WhatsApp Business
API and does not ask for a Business account.

Use `whatsapp_control` with action `open` (or `status`) to launch the
JERVIS browser session. On first use, JERVIS starts its own persistent browser
automation profile. That profile is separate when your normal browser is
already running, so it may show a WhatsApp QR code even though WhatsApp is
already open in your usual browser. Link only your own account by scanning the
QR code from WhatsApp's **Linked devices** screen on your phone. WhatsApp
documents linked-device setup and management in its
[Linked devices help page](https://faq.whatsapp.com/378279804439436/?cms_platform=web).

The `whatsapp_control` send action (also used by the general messaging tool)
searches for an exact contact name, checks the active conversation, then checks
the new outgoing message. If it cannot verify the contact or the
message, it reports failure and does not fall back to blind keyboard sending.
Review linked devices on your phone and remove any device you no longer use.

WhatsApp Web's page structure can change. The selectors in this browser driver
therefore need a real local test after installation; a failed check should stop
the send rather than guess.

## Computer control update

Named screen clicks use JERVIS's accessibility-based screen reader and
input actuator. It prefers a real enabled control from the active application's
accessibility tree, refuses ambiguous matches, uses the guarded actuator, and
checks the screen afterward. When JERVIS itself is in front, supply the target
application name (for example, Chrome or Firefox) so it can focus the correct
window before scanning.

Keyboard shortcuts, Enter/Tab, scrolling, pointer movement, and dragging also
use the guarded actuator. Text entry and paste require one clearly focused
editable control; clearing a field requires one focused editable control and
is refused for protected/password fields. Unicode text uses the actuator's
layout-independent delivery path rather than assuming a US keyboard layout.

A click or keystroke being delivered is not the same as the larger task being
complete. JERVIS reports unverified when it cannot observe a screen change.
Applications that expose no accessibility controls may still need a future
visual fallback; the current named-click path does not invent coordinates.
