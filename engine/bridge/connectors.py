"""Unified 150+ App Connections Hub combining Native Plugins, MCP, and OAuth Aggregators."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from bridge.database import LocalDatabase
from bridge.event_bus import bus

PLUGINS_DIR = Path(__file__).resolve().parent.parent / "plugins"

# Curated catalog spanning core channels, native MIDCRUSH plugins, Google Workspace,
# social publishing, developer tools, productivity, CRM, finance, and automation
# (paired with MCP + optional Composio / Pipedream / Nango OAuth aggregators for 150+ apps).
CONNECTOR_CATALOG: list[dict[str, Any]] = [
    # Core Local / Real-Time Channels (always available on Windows desktop)
    {"id": "voice", "name": "Voice", "category": "Core Channels", "backend": "native", "network_node": True, "description": "Live audio input/output & selectable voice models"},
    {"id": "chat", "name": "Chat", "category": "Core Channels", "backend": "native", "network_node": True, "description": "Multi-modal local conversation engine"},
    {"id": "windows_os", "name": "Windows OS", "category": "Core Channels", "backend": "native", "network_node": True, "description": "Native window control, UI Automation, input & telemetry"},
    {"id": "browser", "name": "Browser", "category": "Core Channels", "backend": "native", "network_node": True, "description": "Local Playwright + optional Browserbase cloud browser"},
    {"id": "web_search", "name": "Web", "category": "Core Channels", "backend": "native", "network_node": True, "description": "Live web research & verified page fetching"},
    {"id": "files", "name": "Files", "category": "Core Channels", "backend": "native", "network_node": True, "description": "Local vault, PDF/DOCX/PPTX/XLSX & image assets"},

    # Google Workspace (native plugins + OAuth)
    {"id": "gmail", "name": "Gmail", "category": "Google Workspace", "backend": "native_plugin", "plugin": "gmail_control", "network_node": True, "description": "Search, summarize, draft, and send emails with approval"},
    {"id": "google_calendar", "name": "Google Calendar", "category": "Google Workspace", "backend": "native_plugin", "plugin": "calendar_control", "network_node": True, "description": "List, schedule, and manage meetings & reminders"},
    {"id": "google_drive", "name": "Google Drive", "category": "Google Workspace", "backend": "native_plugin", "plugin": "google_workspace", "network_node": True, "description": "Browse, save, and organize cloud documents"},
    {"id": "google_docs", "name": "Google Docs", "category": "Google Workspace", "backend": "native_plugin", "plugin": "google_workspace", "network_node": True, "description": "Create and update structured research docs"},
    {"id": "google_sheets", "name": "Google Sheets", "category": "Google Workspace", "backend": "native_plugin", "plugin": "google_workspace", "network_node": False, "description": "Append rows, generate summaries & trackers"},

    # Developer & Cloud (native plugins)
    {"id": "github", "name": "GitHub", "category": "Developer & Cloud", "backend": "native_plugin", "plugin": "github_control", "network_node": True, "description": "Repos, issues, pull requests & code inspection"},
    {"id": "supabase", "name": "Supabase", "category": "Developer & Cloud", "backend": "native_plugin", "plugin": "supabase_control", "network_node": False, "description": "Optional cloud database, storage & multi-device sync"},
    {"id": "jira", "name": "Jira", "category": "Developer & Cloud", "backend": "native_plugin", "plugin": "jira", "network_node": False, "description": "JQL issue search & sprint tracking"},
    {"id": "azure_devops", "name": "Azure DevOps", "category": "Developer & Cloud", "backend": "native_plugin", "plugin": "azure_devops", "network_node": False, "description": "Boards, pipelines & repository queries"},
    {"id": "forgejo", "name": "Forgejo / Gitea", "category": "Developer & Cloud", "backend": "native_plugin", "plugin": "forgejo", "network_node": False, "description": "Self-hosted Git & issue tracking"},
    {"id": "browserbase", "name": "Browserbase", "category": "Developer & Cloud", "backend": "oauth_aggregator", "network_node": False, "description": "Cloud headless browser sessions for web automation"},
    {"id": "vercel", "name": "Vercel", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "Deployments, logs & preview domains"},
    {"id": "linear", "name": "Linear", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "Issue tracking, cycles & roadmaps"},
    {"id": "sentry", "name": "Sentry", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "Error monitoring & stack trace triage"},
    {"id": "cloudflare", "name": "Cloudflare", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "DNS, Workers, R2 & tunnel management"},
    {"id": "gitlab", "name": "GitLab", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "Projects, MRs & CI/CD pipelines"},
    {"id": "docker", "name": "Docker", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "Containers, images & compose logs"},
    {"id": "postgres", "name": "PostgreSQL", "category": "Developer & Cloud", "backend": "mcp_or_composio", "network_node": False, "description": "Read/query local & remote Postgres databases"},

    # Messaging & Communication (native plugins + aggregator)
    {"id": "whatsapp", "name": "WhatsApp", "category": "Messaging", "backend": "native_plugin", "plugin": "whatsapp_control", "network_node": False, "description": "Personal WhatsApp reading & approval-gated sending"},
    {"id": "telegram", "name": "Telegram", "category": "Messaging", "backend": "native_plugin", "plugin": "telegram", "network_node": False, "description": "Bot alerts, remote commands & message routing"},
    {"id": "discord", "name": "Discord", "category": "Messaging", "backend": "native_plugin", "plugin": "discord", "network_node": False, "description": "Channels, webhooks & community summaries"},
    {"id": "slack", "name": "Slack", "category": "Messaging", "backend": "mcp_or_composio", "network_node": False, "description": "Channels, threads, DMs & workflow alerts"},
    {"id": "outlook", "name": "Microsoft Outlook", "category": "Messaging", "backend": "oauth_aggregator", "network_node": False, "description": "Inbox search, drafts & calendar sync"},
    {"id": "teams", "name": "Microsoft Teams", "category": "Messaging", "backend": "oauth_aggregator", "network_node": False, "description": "Meetings, chats & team notifications"},
    {"id": "zoom", "name": "Zoom", "category": "Messaging", "backend": "oauth_aggregator", "network_node": False, "description": "Meeting scheduling & transcript summaries"},

    # Social & Publishing (matches reference video)
    {"id": "instagram", "name": "Instagram", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": True, "description": "Create & publish posts from uploaded images (approval gated)"},
    {"id": "linkedin", "name": "LinkedIn", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": True, "description": "Draft & schedule professional posts and updates"},
    {"id": "youtube", "name": "YouTube", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": False, "description": "Channel analytics, transcripts & upload drafts"},
    {"id": "x_twitter", "name": "X / Twitter", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": False, "description": "Threads, mentions & scheduled posts"},
    {"id": "tiktok", "name": "TikTok", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": False, "description": "Short-form video metadata & drafts"},
    {"id": "reddit", "name": "Reddit", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": False, "description": "Subreddit monitoring & research"},
    {"id": "wordpress", "name": "WordPress", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": False, "description": "Blog drafts & article publishing"},
    {"id": "medium", "name": "Medium", "category": "Social & Publishing", "backend": "oauth_aggregator", "network_node": False, "description": "Publish formatted essays & tutorials"},

    # Productivity & Notes
    {"id": "notion", "name": "Notion", "category": "Productivity & Notes", "backend": "mcp_or_composio", "network_node": True, "description": "Pages, databases, meeting notes & knowledge hubs"},
    {"id": "notes_vault", "name": "Notes Vault", "category": "Productivity & Notes", "backend": "native_plugin", "plugin": "notes_vault", "network_node": False, "description": "Local Markdown notes vault preserved from MIDCRUSH"},
    {"id": "obsidian", "name": "Obsidian", "category": "Productivity & Notes", "backend": "mcp_or_composio", "network_node": False, "description": "Local knowledge graph & daily notes"},
    {"id": "airtable", "name": "Airtable", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Structured tables, automations & CRM views"},
    {"id": "asana", "name": "Asana", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Tasks, milestones & team workloads"},
    {"id": "trello", "name": "Trello", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Boards, lists & card automation"},
    {"id": "clickup", "name": "ClickUp", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Workspace tasks, docs & time tracking"},
    {"id": "figma", "name": "Figma", "category": "Productivity & Notes", "backend": "mcp_or_composio", "network_node": False, "description": "Inspect design frames, tokens & comments"},
    {"id": "dropbox", "name": "Dropbox", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Cloud file sync & sharing"},
    {"id": "onedrive", "name": "OneDrive", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Windows cloud storage & Office files"},
    {"id": "calendly", "name": "Calendly", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Booking links & invitee automation"},
    {"id": "spotify", "name": "Spotify", "category": "Productivity & Notes", "backend": "oauth_aggregator", "network_node": False, "description": "Playback control & focus playlists"},

    # Business, CRM & Commerce
    {"id": "stripe", "name": "Stripe", "category": "Business & CRM", "backend": "mcp_or_composio", "network_node": False, "description": "Invoices, payments & subscription metrics"},
    {"id": "hubspot", "name": "HubSpot", "category": "Business & CRM", "backend": "oauth_aggregator", "network_node": False, "description": "Contacts, deals & follow-up sequences"},
    {"id": "salesforce", "name": "Salesforce", "category": "Business & CRM", "backend": "oauth_aggregator", "network_node": False, "description": "Pipeline records & account briefs"},
    {"id": "shopify", "name": "Shopify", "category": "Business & CRM", "backend": "oauth_aggregator", "network_node": False, "description": "Orders, inventory & store insights"},
    {"id": "zendesk", "name": "Zendesk", "category": "Business & CRM", "backend": "oauth_aggregator", "network_node": False, "description": "Ticket summaries & reply drafts"},
    {"id": "intercom", "name": "Intercom", "category": "Business & CRM", "backend": "oauth_aggregator", "network_node": False, "description": "Support conversations & tagging"},
    {"id": "mailchimp", "name": "Mailchimp", "category": "Business & CRM", "backend": "oauth_aggregator", "network_node": False, "description": "Newsletters & audience segments"},
    {"id": "phone_companion", "name": "Phone Companion", "category": "Core Channels", "backend": "native_plugin", "plugin": "phone_companion", "network_node": False, "description": "FastAPI QR-linked mobile remote dashboard"},
]

# Full 150+ aggregator capability list for searchable discovery
AGGREGATOR_EXTRA_NAMES = [
    ("monday", "Monday.com", "Productivity & Notes"), ("basecamp", "Basecamp", "Productivity & Notes"),
    ("todoist", "Todoist", "Productivity & Notes"), ("evernote", "Evernote", "Productivity & Notes"),
    ("coda", "Coda", "Productivity & Notes"), ("miro", "Miro", "Productivity & Notes"),
    ("canva", "Canva", "Social & Publishing"), ("buffer", "Buffer", "Social & Publishing"),
    ("hootsuite", "Hootsuite", "Social & Publishing"), ("pinterest", "Pinterest", "Social & Publishing"),
    ("threads", "Threads", "Social & Publishing"), ("bluesky", "Bluesky", "Social & Publishing"),
    ("substack", "Substack", "Social & Publishing"), ("ghost", "Ghost", "Social & Publishing"),
    ("webflow", "Webflow", "Social & Publishing"), ("framer", "Framer", "Social & Publishing"),
    ("twitch", "Twitch", "Social & Publishing"), ("vimeo", "Vimeo", "Social & Publishing"),
    ("pipedrive", "Pipedrive", "Business & CRM"), ("zoho_crm", "Zoho CRM", "Business & CRM"),
    ("freshdesk", "Freshdesk", "Business & CRM"), ("helpscout", "Help Scout", "Business & CRM"),
    ("quickbooks", "QuickBooks", "Business & CRM"), ("xero", "Xero", "Business & CRM"),
    ("paypal", "PayPal", "Business & CRM"), ("lemon_squeezy", "Lemon Squeezy", "Business & CRM"),
    ("brevo", "Brevo", "Business & CRM"), ("convertkit", "Kit / ConvertKit", "Business & CRM"),
    ("typeform", "Typeform", "Productivity & Notes"), ("tally", "Tally", "Productivity & Notes"),
    ("google_forms", "Google Forms", "Google Workspace"), ("google_slides", "Google Slides", "Google Workspace"),
    ("google_analytics", "Google Analytics", "Business & CRM"), ("google_ads", "Google Ads", "Business & CRM"),
    ("meta_ads", "Meta Ads", "Business & CRM"), ("twilio", "Twilio", "Messaging"),
    ("resend", "Resend", "Messaging"), ("sendgrid", "SendGrid", "Messaging"),
    ("front", "Front", "Messaging"), ("signal", "Signal", "Messaging"),
    ("aws_s3", "AWS S3", "Developer & Cloud"), ("aws_lambda", "AWS Lambda", "Developer & Cloud"),
    ("gcp", "Google Cloud", "Developer & Cloud"), ("azure", "Microsoft Azure", "Developer & Cloud"),
    ("netlify", "Netlify", "Developer & Cloud"), ("render", "Render", "Developer & Cloud"),
    ("railway", "Railway", "Developer & Cloud"), ("fly_io", "Fly.io", "Developer & Cloud"),
    ("firebase", "Firebase", "Developer & Cloud"), ("mongodb", "MongoDB", "Developer & Cloud"),
    ("redis", "Redis", "Developer & Cloud"), ("mysql", "MySQL", "Developer & Cloud"),
    ("snowflake", "Snowflake", "Developer & Cloud"), ("bigquery", "BigQuery", "Developer & Cloud"),
    ("posthog", "PostHog", "Developer & Cloud"), ("datadog", "Datadog", "Developer & Cloud"),
    ("grafana", "Grafana", "Developer & Cloud"), ("pagerduty", "PagerDuty", "Developer & Cloud"),
    ("bitbucket", "Bitbucket", "Developer & Cloud"), ("circle_ci", "CircleCI", "Developer & Cloud"),
    ("npm", "npm Registry", "Developer & Cloud"), ("huggingface", "Hugging Face", "Developer & Cloud"),
    ("elevenlabs", "ElevenLabs", "Developer & Cloud"), ("openai_api", "OpenAI", "Developer & Cloud"),
    ("anthropic", "Anthropic", "Developer & Cloud"), ("gemini", "Google Gemini", "Developer & Cloud"),
    ("perplexity", "Perplexity", "Developer & Cloud"), ("tavily", "Tavily Search", "Developer & Cloud"),
    ("firecrawl", "Firecrawl", "Developer & Cloud"), ("apify", "Apify", "Developer & Cloud"),
    ("zapier", "Zapier", "Developer & Cloud"), ("make", "Make.com", "Developer & Cloud"),
    ("n8n", "n8n", "Developer & Cloud"), ("box", "Box", "Productivity & Notes"),
    ("google_contacts", "Google Contacts", "Google Workspace"), ("google_tasks", "Google Tasks", "Google Workspace"),
    ("apple_icloud", "iCloud Calendar", "Productivity & Notes"), ("ms_todo", "Microsoft To Do", "Productivity & Notes"),
    ("ms_excel", "Microsoft Excel", "Productivity & Notes"), ("ms_word", "Microsoft Word", "Productivity & Notes"),
    ("docusign", "DocuSign", "Business & CRM"), ("pandadoc", "PandaDoc", "Business & CRM"),
    ("gusto", "Gusto", "Business & CRM"), ("greenhouse", "Greenhouse", "Business & CRM"),
    ("lever", "Lever", "Business & CRM"), ("workday", "Workday", "Business & CRM"),
    ("woocommerce", "WooCommerce", "Business & CRM"), ("ebay", "eBay", "Business & CRM"),
    ("gumroad", "Gumroad", "Business & CRM"), ("patreon", "Patreon", "Business & CRM"),
    ("unsplash", "Unsplash", "Social & Publishing"), ("pexels", "Pexels", "Social & Publishing"),
    ("cloudinary", "Cloudinary", "Developer & Cloud"), ("mux", "Mux Video", "Developer & Cloud"),
]

for _cid, _name, _cat in AGGREGATOR_EXTRA_NAMES:
    CONNECTOR_CATALOG.append(
        {
            "id": _cid,
            "name": _name,
            "category": _cat,
            "backend": "oauth_aggregator",
            "network_node": False,
            "description": f"Available via Composio / Pipedream / Nango OAuth gateway or MCP server",
        }
    )


class ConnectionsManager:
    """Tracks native plugins, MCP servers, and 150+ OAuth apps with periodic sync polling."""

    def __init__(self, db: LocalDatabase) -> None:
        self.db = db
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def discover_native_plugins(self) -> list[str]:
        if not PLUGINS_DIR.exists():
            return []
        return sorted(
            p.stem
            for p in PLUGINS_DIR.glob("*.py")
            if not p.name.startswith("_") and p.stem != "__init__"
        )

    def list_apps(self, search: str = "", category: str = "") -> list[dict[str, Any]]:
        states = self.db.get_connection_states()
        native_files = set(self.discover_native_plugins())
        q = search.strip().lower()
        cat = category.strip().lower()

        items: list[dict[str, Any]] = []
        for entry in CONNECTOR_CATALOG:
            if q and q not in entry["name"].lower() and q not in entry["description"].lower() and q not in entry["category"].lower():
                continue
            if cat and cat != "all" and entry["category"].lower() != cat:
                continue
            st = states.get(entry["id"], {})
            plugin_name = entry.get("plugin")
            plugin_present = bool(plugin_name and plugin_name in native_files)
            items.append(
                {
                    **entry,
                    "plugin_present": plugin_present,
                    "status": st.get("status", "disconnected"),
                    "item_count": int(st.get("item_count", 0) or 0),
                    "account_label": st.get("account_label", ""),
                    "last_synced_at": st.get("last_synced_at"),
                }
            )
        return items

    def categories(self) -> list[str]:
        seen: list[str] = []
        for entry in CONNECTOR_CATALOG:
            if entry["category"] not in seen:
                seen.append(entry["category"])
        return seen

    def network_graph_snapshot(self) -> dict[str, Any]:
        apps = self.list_apps()
        featured = [a for a in apps if a.get("network_node")]
        # Also include any dynamically connected non-default apps (up to 16 total visible nodes)
        connected_extra = [
            a for a in apps if not a.get("network_node") and a["status"] == "connected"
        ][:4]
        nodes = featured + connected_extra
        active_count = sum(1 for n in nodes if n["status"] == "connected")
        total_connected = sum(1 for a in apps if a["status"] == "connected")
        return {
            "live": True,
            "active_links": active_count,
            "total_links": len(nodes),
            "total_catalog_apps": len(apps),
            "total_connected_apps": total_connected,
            "nodes": nodes,
            "last_synced_at": time.time(),
        }

    def connect(self, app_id: str, account_label: str = "") -> dict[str, Any]:
        known = {e["id"]: e for e in CONNECTOR_CATALOG}
        if app_id not in known:
            raise KeyError(f"Unknown app id: {app_id}")
        entry = known[app_id]
        label = account_label or f"{entry['name']} ({entry['backend'].replace('_', ' ')})"
        state = self.db.set_connection_state(app_id, "connected", item_count=0, account_label=label)
        self.db.log_activity("connection", app_id, f"Connected {entry['name']}", label, "ok")
        bus.publish("connection.updated", {"app_id": app_id, **state})
        return {**entry, **state}

    def disconnect(self, app_id: str) -> dict[str, Any]:
        known = {e["id"]: e for e in CONNECTOR_CATALOG}
        if app_id not in known:
            raise KeyError(f"Unknown app id: {app_id}")
        entry = known[app_id]
        state = self.db.set_connection_state(app_id, "disconnected", item_count=0, account_label="")
        self.db.log_activity("connection", app_id, f"Disconnected {entry['name']}", "", "ok")
        bus.publish("connection.updated", {"app_id": app_id, **state})
        return {**entry, **state}

    def sync_all(self) -> dict[str, Any]:
        """Refresh health & live counts for connected channels/apps (called every 30-60s)."""
        now = time.time()
        file_count = len(self.db.list_files())
        msg_count = self.db.metrics_summary()["messages"]
        self.db.set_connection_state("files", "connected", file_count, "Local Vault")
        self.db.set_connection_state("chat", "connected", msg_count, "Local Session")
        self.db.set_connection_state("voice", "connected", 0, "Local Audio Context")
        self.db.set_connection_state("windows_os", "connected", 0, "Windows Control Engine")
        self.db.set_connection_state("browser", "connected", 0, "Playwright Local")

        snapshot = self.network_graph_snapshot()
        bus.publish("connections.synced", snapshot)
        return snapshot

    def start_poller(self, interval_seconds: int = 30) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()

        def _loop() -> None:
            interval = max(15, int(interval_seconds))
            while not self._stop_event.wait(interval):
                try:
                    self.sync_all()
                except Exception:
                    pass

        self._thread = threading.Thread(target=_loop, name="jarvis-sync-poller", daemon=True)
        self._thread.start()

    def stop_poller(self) -> None:
        self._stop_event.set()
