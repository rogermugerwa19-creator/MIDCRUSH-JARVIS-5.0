# JARVIS Workspace and Google Workspace setup

## JARVIS Workspace

1. Start JARVIS on Windows.
2. Select **WORKSPACE** in the bottom dock.
3. Choose a scope: Full workspace, PC control, Browser, Files and folders, Research and planning, Repositories, Connected apps, or Documents and notes.
4. Describe the outcome you want, not just a sequence of clicks.
5. Select **SEND TASK TO JARVIS**.

JARVIS sends the task to the existing Gemini session. It is instructed to plan, use the tools available to the current installation, verify important results, and report missing tools instead of pretending they worked. Recent Workspace requests are saved locally in `%LOCALAPPDATA%\\MIDCRUSH-JARVIS\\workspace_history.json` (up to 20 entries) and the latest eight are shown in the panel. This history contains task text, not execution transcripts or proof of completion.

Workspace mode does not bypass existing approvals. JARVIS must still ask before sending messages, deleting or overwriting files, submitting consequential forms, making purchases, or changing important system settings.

The workspace panel is an orchestration interface, not a promise that every Windows application is already controllable. Windows UI Automation, browser access, and the actual application controls determine what can be operated. Test each important workflow on the target PC before relying on it.

## Connect Google Workspace

The Google connector uses the user's own Google OAuth Desktop application. It does not ask for a Google account password.

### 1. Create a Google Cloud project

1. Open https://console.cloud.google.com/.
2. Create or select a project.
3. Open **APIs & Services → Library** and enable Gmail API, Google Calendar API, Google Drive API, Google Sheets API, Google Tasks API, and YouTube Data API v3.

### 2. Configure OAuth

1. Open Google Auth Platform (or **APIs & Services → OAuth consent screen**, depending on the console layout).
2. Configure the consent screen for your own use. If the app is in Testing mode, add the Google account you will use as a test user.
3. Open **APIs & Services → Credentials**.
4. Choose **Create Credentials → OAuth client ID**.
5. Select **Desktop app** as the application type.
6. Copy the generated client ID and client secret.

Only use OAuth credentials from a Google Cloud project you created or trust. Do not give JARVIS your Google password.

### 3. Connect inside JARVIS

1. Open **PLUGINS HUB → PLUGIN SETTINGS**.
2. Find **Google Workspace account**.
3. Paste the OAuth Desktop client ID and client secret.
4. Select **SAVE**. The client secret is stored separately using Windows DPAPI; it is not written to api_keys.json.
5. Select **CONNECT GOOGLE ACCOUNT**.
6. Complete Google's sign-in and consent flow in the browser that opens.
7. After installing an update that adds Gmail sending, Sheets editing or Google Tasks, reconnect Google Workspace and approve the additional Gmail send, Sheets write and Tasks permissions. Existing tokens do not gain new permissions automatically.

JARVIS stores the OAuth token encrypted with Windows DPAPI for the current Windows user under `%LOCALAPPDATA%\MIDCRUSH-JARVIS\credentials`. The token is not committed to GitHub.

### Current Google connector permissions

- Gmail: search messages and create drafts. Sending is available only after JARVIS displays the exact recipient, subject and body on its HUD and the user presses CONFIRM. CANCEL leaves the message unsent.
- Calendar: read upcoming events and create a new event only after the exact title, start, end and description are shown on the JARVIS confirmation HUD and the user presses CONFIRM. Start/end must include timezone offsets.
- Drive: search file names and indexed file content, and view file metadata.
- Sheets: read specified ranges and update a bounded cell range only after JARVIS displays the spreadsheet ID, A1 range and exact values on its HUD and the user presses CONFIRM. Updates use RAW input so cell contents are not executed as formulas. CANCEL leaves the sheet unchanged.
- YouTube: read channel title, custom URL, description and statistics, and list the latest uploads from the channel's uploads playlist.
- Google Tasks: list tasks in the default task list; create tasks and mark tasks completed only after the exact task details are shown on the JARVIS confirmation HUD and the user presses CONFIRM. The Tasks API must be enabled and Google Workspace must be reconnected to grant the Tasks scope.

Some Google APIs must be enabled in the Cloud project before their corresponding operation will work. Google's consent screen may also show an unverified-app warning for a personal project; proceed only if you created that OAuth client and recognise the requested permissions.

## Connect GitHub (read-only)

1. Open https://github.com/settings/personal-access-tokens/new.
2. Create a **fine-grained personal access token**. Give it a clear name and a short expiry.
3. Select only the repositories JARVIS needs to inspect.
4. Grant read-only access to **Metadata**, **Issues**, and **Pull requests**. Do not grant write permissions for this connector.
5. Copy the token once.
6. In JARVIS, open **PLUGINS HUB → PLUGIN SETTINGS → GitHub account (read-only)**.
7. Paste the token and choose **CONNECT / TEST GITHUB**.

The token is encrypted with Windows DPAPI for the current Windows account. It is not stored in the repository or in api_keys.json. JARVIS can list repositories, issues and pull requests, inspect one issue or pull request (including labels, assignees, branch refs, draft/mergeable state and description), search issues/PRs within a repository, and read repository summaries. This connector remains read-only: it cannot create issues, comment, edit, close, merge or delete GitHub resources.

## Local Notes Vault

Notes Vault is available without a cloud account. Ask JARVIS to save a note, list saved notes, search notes, or read a note. Markdown files are stored under `%LOCALAPPDATA%\\MIDCRUSH-JARVIS\\notes` for the current Windows user. The plugin has size and note-count limits and does not delete notes or sync them to another device. Back up this folder separately if you need a copy.

## Current integration status

- Google Workspace: Gmail search/drafts/approval-gated sending, Calendar upcoming events and approval-gated event creation, Drive name and indexed-content search, Sheets range read/approval-gated updates, Google Tasks list/create/complete with confirmation, YouTube channel details/statistics/latest uploads. Notes Vault: local Markdown create/list/search/read.
- GitHub: read-only repository, issue and pull-request access.
- Jira Cloud: read-only project listing, issue search and ticket detail inspection; account sign-in required.
- WhatsApp Personal: QR-linked WhatsApp Web driver; outgoing messages require the separate send-message confirmation.
- Telegram: bot identity, bot updates and confirmation-gated bot messages.
- Discord: bot identity, accessible channel listing, recent channel messages and confirmation-gated bot messages.
- These are separate integrations. Personal Telegram and personal Discord account access are not provided.


## Connect WhatsApp Personal

This connector uses WhatsApp Web in a separate JARVIS-controlled browser profile. It does not require WhatsApp Business and does not ask for your WhatsApp password.

1. Make sure Google Chrome is installed. If Chrome is unavailable, install the Playwright Chromium browser using the command shown in the connection error.
2. Open JARVIS → **PLUGINS HUB → PLUGIN SETTINGS**.
3. Find **WhatsApp Personal** and select **CONNECT / LINK WHATSAPP PERSONAL**.
4. A dedicated WhatsApp Web window opens. On your phone, open WhatsApp → Linked devices → Link a device, then scan the QR code in that JARVIS window.
5. Wait for JARVIS to report that the account is linked.

JARVIS keeps this browser profile separately under `%LOCALAPPDATA%\MIDCRUSH-JARVIS\whatsapp_personal_profile`. Your normal Chrome profile is not modified.

The dedicated Playwright sender does not depend on optional PyAutoGUI. When sending a WhatsApp message, JARVIS must show the exact recipient and message on its confirmation panel first. The driver searches for one exact contact, checks the conversation header, and verifies that the outgoing message appears. If the recipient is ambiguous or the screen cannot be verified, it refuses to send. It does not fall back to blind keyboard typing.

## Connect Telegram (bot integration)

This is a Telegram **bot** connection, not a connector to a personal Telegram account.

1. In Telegram, open the official **@BotFather** account and create a bot.
2. Copy the bot token it gives you. Keep it private.
3. Open JARVIS → **PLUGINS HUB → PLUGIN SETTINGS**.
4. Find **Telegram bot connection**, paste the token and select **CONNECT / TEST TELEGRAM BOT**.
5. Open your new bot in Telegram and send it a message so the bot receives an update.

JARVIS can check the bot identity and read recent updates delivered to that bot. To send a message, it requires an on-screen confirmation showing the exact chat ID and message. It cannot read your personal Telegram conversations.

The bot token is stored using Windows DPAPI and is not written to the repository or plaintext plugin settings.

## Integration status

- Implemented connector code: Google Workspace, GitHub read-only, WhatsApp Personal (QR-linked WhatsApp Web), Telegram Bot API.
- Implemented connector code: Discord bot (server channels and approved messages).
- Real sign-in and messaging tests still need to be performed on the target Windows PC. Automated tests do not prove that the user's accounts are linked or that WhatsApp's live interface has not changed.


## Connect Discord (bot integration)

This connector uses a bot account, not your personal Discord login.

1. Open https://discord.com/developers/applications and create an application.
2. Open its **Bot** page and add a bot if one is not already present.
3. Copy or reset the bot token. Keep it private and never paste it into a public chat or GitHub issue.
4. Under **OAuth2 → URL Generator**, select the `bot` scope. Grant only the permissions needed in the server and channels where you intend to use it: View Channels, Read Message History, and Send Messages.
5. Open the generated invite URL and add the bot to your server, if you have permission to do so.
6. In JARVIS, open **PLUGINS HUB → PLUGIN SETTINGS → Discord bot connection**.
7. Paste the bot token and select **CONNECT / TEST DISCORD BOT**.

JARVIS can verify the bot, list accessible text channels when given a server ID, and read recent messages from a channel the bot can access. To send a message, JARVIS asks for on-screen confirmation showing the exact channel ID and message. It does not log in as your personal Discord account.

The bot token is encrypted with Windows DPAPI and is not stored in the repository or plaintext plugin settings.


## Connect GitLab and Bitbucket Cloud (read-only)

JARVIS now has a separate **Repository Hub** for GitLab and Bitbucket Cloud. GitHub remains available through its own connector. GitHub can list and inspect repositories, read summaries, list and search issues, list pull requests, inspect individual items, list branches and commits, and read a bounded text file from a named branch. The Repository Hub provides similar inspection for GitLab and Bitbucket Cloud. File reads are limited to repository-relative paths, reject traversal and binary files, and are capped at 128 KB input / 16,000 displayed characters. It does not create branches, commit or push code, create issues, comment, merge, close or delete repository data.

### GitLab
1. Open https://gitlab.com/-/user_settings/personal_access_tokens.
2. Create a personal access token with **read_api** only and a short expiry.
3. In JARVIS → **PLUGINS HUB → PLUGIN SETTINGS → GitLab and Bitbucket accounts**, paste it into the GitLab token field.
4. Select **CONNECT / TEST REPOSITORY ACCOUNTS**.

### Bitbucket Cloud
1. Open your Atlassian account security settings and create an API token with repository read permissions.
2. In the same JARVIS settings section, enter your Atlassian account email address and API token.
3. Select **CONNECT / TEST REPOSITORY ACCOUNTS**.

You may connect either provider or both. Tokens are stored with Windows DPAPI and are not written to api_keys.json or the repository. Use the provider field in a repository request: `gitlab` or `bitbucket`. The connector also supports `list_branches`, `list_commits` and `read_file` for source inspection. For GitLab, owner is the namespace and repo is the project path or ID. For Bitbucket, owner is the workspace and repo is the repository slug.

## Workspace submission status

The Workspace panel now shows a live submission status: **SENDING**, **NOT SENT**, **NOT ACCEPTED**, **ACCEPTED BY SESSION**, or **SUBMISSION RETURNED**. These labels describe only the hand-off to the active JARVIS session. They do not mean that the requested multi-step task finished. Check JARVIS's response and the actual PC/app state before treating any task as complete. If the session is unavailable, the panel reports that the request was not sent or accepted; it does not silently queue work for later.

## Repository-aware Workspace scopes

Workspace now includes dedicated **Repositories**, **Connected apps**, and **Documents and notes** scopes. Repository tasks must identify the host and exact project before inspection. The current GitHub, GitLab, Bitbucket, Supabase, Azure DevOps and Forgejo/Gitea connectors are read-only; Workspace can research and prepare a change plan, but cannot claim it committed, pushed, merged or changed a remote repository. Connected-app tasks must verify that the account is linked before relying on it, and consequential actions continue to use the existing confirmation prompts.


## Connect Supabase (read-only project inspection)

The Supabase connector uses the Supabase Management API. It can list accessible projects, inspect basic project metadata, and list database branches. It deliberately does **not** read database rows, execute SQL, retrieve API keys or secrets, inspect billing, deploy functions, or change project settings.

1. Open https://supabase.com/dashboard/account/tokens.
2. Create a scoped personal access token with **Projects (account-wide) → Read only** for project listing, and **Project settings → Read only** for project metadata. To list database branches, also grant **Development branches → Read only** and/or **Production branches → Read only**, as applicable.
3. Open JARVIS → **PLUGINS HUB → PLUGIN SETTINGS → Supabase account (read-only)**.
4. Paste the token and select **CONNECT / TEST SUPABASE**.

The token is protected with Windows DPAPI and is not stored in the repository or plaintext plugin settings. Use `list_projects` to discover project references, `get_project` with a project ref to inspect metadata, and `list_branches` to inspect branch names and statuses. Prefer a scoped token over a legacy full-access token.


## Connect Azure DevOps (read-only)

The Azure DevOps connector can list projects and Git repositories, inspect branches, recent commits and active pull requests, and read bounded UTF-8 text files from a selected branch. File reads reject traversal and binary content and are limited to 128 KB input and 16,000 displayed characters. It uses GET-only API calls and cannot push code, edit work items, change pipelines, approve or complete pull requests, or delete resources.

1. In Azure DevOps, open User settings → Personal access tokens.
2. Create a token with only the required read scopes: Code (Read) and Project and Team (Read). Restrict it to the organization and set an expiry.
3. Open JARVIS → PLUGINS HUB → PLUGIN SETTINGS → Azure DevOps account (read-only).
4. Enter the organization name and PAT, then select CONNECT / TEST AZURE DEVOPS.

The PAT is validated against the selected organization before being saved with Windows DPAPI. Do not paste it into chat or source files. The available operations are list_projects, list_repositories, list_branches, list_commits, list_pull_requests and read_file. For read_file, supply the project, repository, branch and repository-relative path (for example `src/app.py`).


## Connect Forgejo, Gitea or Codeberg (read-only)

The Forgejo connector supports Codeberg and other Forgejo/Gitea instances. It can list repositories, inspect project summaries, branches, commits, issues and pull requests, and read bounded UTF-8 text files. It uses GET-only API calls; no commits, file writes, issue creation, merges or deletes are available.

1. Open JARVIS → PLUGINS HUB → PLUGIN SETTINGS → Forgejo / Gitea / Codeberg account.
2. Enter your instance URL. For Codeberg, use https://codeberg.org. Self-hosted instances must use HTTPS.
3. A personal access token is optional for public repository search, but required to list your account's repositories and access private repositories. Use the minimum read-only repository scope.
4. Select CONNECT / TEST FORGEJO. A supplied token is validated before being stored with Windows DPAPI.

For public browsing without a token, provide a repository search term. Authenticated accounts can list their own repositories. File reads reject traversal and binary content and are limited to 128 KB input and 16,000 displayed characters.


## Connect Jira Cloud (read-only)

The Jira connector can list projects, search issues by text or JQL, and inspect an issue's summary, type, status, priority, assignee, reporter, labels and description. It cannot create or edit issues, transition workflow status, assign work, add comments, or delete data.

1. In your Atlassian account, create an API token from https://id.atlassian.com/manage-profile/security/api-tokens.
2. Open JARVIS → **PLUGINS HUB → PLUGIN SETTINGS → Jira Cloud account (read-only)**.
3. Enter your Jira Cloud site URL (for example `https://example.atlassian.net`), Atlassian account email and API token.
4. Select **CONNECT / TEST JIRA**. JARVIS verifies the account before saving credentials.

The API token is encrypted with Windows DPAPI and is not stored in the repository or plaintext plugin settings. The connector accepts HTTPS Jira Cloud `.atlassian.net` sites only. Use `list_projects`, `search_issues` (optionally with a project key or JQL), and `get_issue` with a key such as `DEMO-123`. Project permissions still apply; the connector only sees data the connected account can read.
