"""Local-first SQLite database for MIDCRUSH-JARVIS 5.0.

Stores conversations, messages, workflows, run logs, approvals, activity events,
uploaded file metadata, MCP server configs, connector statuses, and non-secret
settings. Sensitive API keys & OAuth tokens stay encrypted in the OS secret
store (Windows DPAPI via core/secretstore.py).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ENGINE_DIR / "data"
UPLOADS_DIR = ENGINE_DIR / "uploads"
DB_PATH = DATA_DIR / "jarvis5.db"

_LOCK = threading.RLock()


def _now() -> float:
    return time.time()


def _uid(prefix: str = "id") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class LocalDatabase:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path), timeout=15, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with _LOCK, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    agent_id TEXT DEFAULT 'general',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    agent_id TEXT,
                    tool_calls_json TEXT DEFAULT '[]',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    category TEXT DEFAULT 'automation',
                    is_template INTEGER DEFAULT 0,
                    ask_before_publishing INTEGER DEFAULT 1,
                    schedule_cron TEXT DEFAULT '',
                    enabled INTEGER DEFAULT 1,
                    nodes_json TEXT NOT NULL,
                    edges_json TEXT NOT NULL,
                    last_run_at REAL,
                    last_status TEXT DEFAULT 'idle',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS workflow_runs (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    workflow_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_node_id TEXT,
                    log_json TEXT DEFAULT '[]',
                    output_summary TEXT DEFAULT '',
                    started_at REAL NOT NULL,
                    finished_at REAL
                );

                CREATE TABLE IF NOT EXISTS approvals (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    target TEXT DEFAULT '',
                    payload_json TEXT DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at REAL NOT NULL,
                    resolved_at REAL
                );

                CREATE TABLE IF NOT EXISTS activity (
                    id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    source TEXT NOT NULL,
                    title TEXT NOT NULL,
                    detail TEXT DEFAULT '',
                    status TEXT DEFAULT 'ok',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS files (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    mime_type TEXT DEFAULT 'application/octet-stream',
                    size_bytes INTEGER DEFAULT 0,
                    stored_path TEXT NOT NULL,
                    summary TEXT DEFAULT '',
                    tags_json TEXT DEFAULT '[]',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS mcp_servers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    transport TEXT NOT NULL DEFAULT 'stdio',
                    command_or_url TEXT NOT NULL,
                    args_json TEXT DEFAULT '[]',
                    enabled INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'configured',
                    tool_count INTEGER DEFAULT 0,
                    last_checked_at REAL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS connection_state (
                    app_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'disconnected',
                    item_count INTEGER DEFAULT 0,
                    account_label TEXT DEFAULT '',
                    last_synced_at REAL,
                    config_json TEXT DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )

    def _seed_defaults(self) -> None:
        with _LOCK, self._connect() as conn:
            now = _now()
            # Default settings
            defaults = {
                "theme_mode": "hybrid",
                "accent": "magenta",
                "voice_engine": "gemini_live",
                "voice_model": "gemini-3.1-flash-live-preview",
                "voice_name": "Kore",
                "wake_word_enabled": False,
                "ask_before_publishing": True,
                "poll_interval_seconds": 30,
                "supabase_sync_enabled": False,
                "composio_enabled": False,
                "browserbase_enabled": False,
                "os_permission_mode": "ask_per_app",
                "user_greeting_name": "Operator",
            }
            for k, v in defaults.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value_json, updated_at) VALUES (?, ?, ?)",
                    (k, json.dumps(v), now),
                )

            # Seed one initial welcome conversation if empty
            if conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0] == 0:
                cid = "conv_welcome"
                conn.execute(
                    "INSERT INTO conversations (id, title, agent_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (cid, "Mission Control", "general", now, now),
                )
                conn.execute(
                    "INSERT INTO messages (id, conversation_id, role, content, agent_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        _uid("msg"),
                        cid,
                        "assistant",
                        (
                            "MIDCRUSH-JARVIS 5.0 is online. All 5 specialized agents are ready, "
                            "your local Windows control engine is preserved, and 150+ app connectors "
                            "are available through Native Plugins, MCP, and optional OAuth aggregators. "
                            "Ask me to automate a workflow, manage your desktop, or inspect connected apps."
                        ),
                        "general",
                        now,
                    ),
                )

            # Seed starter workflow templates matching reference video demonstrations
            if conn.execute("SELECT COUNT(*) FROM workflows").fetchone()[0] == 0:
                templates = self._default_workflow_templates(now)
                for wf in templates:
                    conn.execute(
                        """
                        INSERT INTO workflows
                        (id, name, description, category, is_template, ask_before_publishing,
                         schedule_cron, enabled, nodes_json, edges_json, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            wf["id"],
                            wf["name"],
                            wf["description"],
                            wf["category"],
                            1 if wf.get("is_template") else 0,
                            1 if wf.get("ask_before_publishing", True) else 0,
                            wf.get("schedule_cron", ""),
                            1,
                            json.dumps(wf["nodes"]),
                            json.dumps(wf["edges"]),
                            now,
                            now,
                        ),
                    )

            # Seed default connection status rows for primary workspace apps
            if conn.execute("SELECT COUNT(*) FROM connection_state").fetchone()[0] == 0:
                initial_links = [
                    ("voice", "connected", 0, "Local Audio Context", now),
                    ("chat", "connected", 1, "Local Session", now),
                    ("windows_os", "connected", 0, "Windows Control Engine", now),
                    ("browser", "connected", 0, "Playwright Local", now),
                    ("web_search", "connected", 5, "Live Web Search", now),
                    ("files", "connected", 0, "Local Vault", now),
                ]
                for app_id, status, count, label, synced in initial_links:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO connection_state
                        (app_id, status, item_count, account_label, last_synced_at, config_json)
                        VALUES (?, ?, ?, ?, ?, '{}')
                        """,
                        (app_id, status, count, label, synced),
                    )

    @staticmethod
    def _default_workflow_templates(now: float) -> list[dict[str, Any]]:
        return [
            {
                "id": "wf_research_summary_suite",
                "name": "Research -> Gmail, Docs, Sheets & Drive",
                "description": "Researches a topic, drafts an email summary in Gmail, and saves structured outputs to Google Docs, Sheets, and Drive.",
                "category": "productivity",
                "is_template": True,
                "ask_before_publishing": True,
                "schedule_cron": "",
                "nodes": [
                    {"id": "n1", "type": "jarvisNode", "position": {"x": 280, "y": 40}, "data": {"label": "Start", "kind": "trigger", "app": "gmail", "subtitle": "TRIGGER • WHEN YOU RUN IT"}},
                    {"id": "n2", "type": "jarvisNode", "position": {"x": 280, "y": 170}, "data": {"label": "Research agent", "kind": "agent", "agent": "researcher", "subtitle": "AGENT • WEB & SOURCES"}},
                    {"id": "n3", "type": "jarvisNode", "position": {"x": 280, "y": 300}, "data": {"label": "Copywriter", "kind": "agent", "agent": "copywriter", "subtitle": "AGENT • EXECUTIVE BRIEF"}},
                    {"id": "n4", "type": "jarvisNode", "position": {"x": 120, "y": 440}, "data": {"label": "Gmail Draft", "kind": "app", "app": "gmail", "subtitle": "APP • CREATE DRAFT"}},
                    {"id": "n5", "type": "jarvisNode", "position": {"x": 440, "y": 440}, "data": {"label": "Google Docs & Sheets", "kind": "app", "app": "google_docs", "subtitle": "APP • SAVE REPORT"}},
                ],
                "edges": [
                    {"id": "e1", "source": "n1", "target": "n2", "animated": True},
                    {"id": "e2", "source": "n2", "target": "n3", "animated": True},
                    {"id": "e3", "source": "n3", "target": "n4", "animated": True},
                    {"id": "e4", "source": "n3", "target": "n5", "animated": True},
                ],
            },
            {
                "id": "wf_social_publisher",
                "name": "Image Upload -> Caption -> Social Post",
                "description": "Takes an uploaded image from the Files vault, writes a platform caption, asks for approval, and publishes to Instagram or LinkedIn.",
                "category": "social",
                "is_template": True,
                "ask_before_publishing": True,
                "schedule_cron": "",
                "nodes": [
                    {"id": "s1", "type": "jarvisNode", "position": {"x": 260, "y": 40}, "data": {"label": "Uploaded Asset", "kind": "trigger", "app": "files", "subtitle": "TRIGGER • FILE READY"}},
                    {"id": "s2", "type": "jarvisNode", "position": {"x": 260, "y": 170}, "data": {"label": "Image agent", "kind": "agent", "agent": "image", "subtitle": "AGENT • VISUAL CHECK"}},
                    {"id": "s3", "type": "jarvisNode", "position": {"x": 260, "y": 300}, "data": {"label": "Copywriter", "kind": "agent", "agent": "copywriter", "subtitle": "AGENT • CAPTION & TAGS"}},
                    {"id": "s4", "type": "jarvisNode", "position": {"x": 260, "y": 430}, "data": {"label": "Ask before publishing", "kind": "approval", "app": "approval", "subtitle": "GATE • HUMAN CONFIRM"}},
                    {"id": "s5", "type": "jarvisNode", "position": {"x": 260, "y": 560}, "data": {"label": "Publisher", "kind": "agent", "agent": "publisher", "subtitle": "APP • INSTAGRAM / LINKEDIN"}},
                ],
                "edges": [
                    {"id": "se1", "source": "s1", "target": "s2", "animated": True},
                    {"id": "se2", "source": "s2", "target": "s3", "animated": True},
                    {"id": "se3", "source": "s3", "target": "s4", "animated": True},
                    {"id": "se4", "source": "s4", "target": "s5", "animated": True},
                ],
            },
            {
                "id": "wf_morning_briefing",
                "name": "Morning Briefing & Calendar Check",
                "description": "Reads today's calendar events, checks unread emails, captures system health, and speaks a concise morning briefing.",
                "category": "daily",
                "is_template": True,
                "ask_before_publishing": False,
                "schedule_cron": "0 8 * * *",
                "nodes": [
                    {"id": "m1", "type": "jarvisNode", "position": {"x": 260, "y": 40}, "data": {"label": "Daily 08:00", "kind": "trigger", "app": "google_calendar", "subtitle": "SCHEDULE • EVERY MORNING"}},
                    {"id": "m2", "type": "jarvisNode", "position": {"x": 110, "y": 190}, "data": {"label": "Google Calendar", "kind": "app", "app": "google_calendar", "subtitle": "APP • FETCH EVENTS"}},
                    {"id": "m3", "type": "jarvisNode", "position": {"x": 410, "y": 190}, "data": {"label": "Windows Monitor", "kind": "os", "app": "windows_os", "subtitle": "OS • CPU / RAM / DISK"}},
                    {"id": "m4", "type": "jarvisNode", "position": {"x": 260, "y": 340}, "data": {"label": "Assistant agent", "kind": "agent", "agent": "general", "subtitle": "VOICE • SPEAK BRIEFING"}},
                ],
                "edges": [
                    {"id": "me1", "source": "m1", "target": "m2", "animated": True},
                    {"id": "me2", "source": "m1", "target": "m3", "animated": True},
                    {"id": "me3", "source": "m2", "target": "m4", "animated": True},
                    {"id": "me4", "source": "m3", "target": "m4", "animated": True},
                ],
            },
        ]

    # ── Settings ──────────────────────────────────────────────────────────────
    def get_settings(self) -> dict[str, Any]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
        return {r["key"]: json.loads(r["value_json"]) for r in rows}

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        now = _now()
        with _LOCK, self._connect() as conn:
            for k, v in updates.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at
                    """,
                    (k, json.dumps(v), now),
                )
        return self.get_settings()

    # ── Conversations & Messages ──────────────────────────────────────────────
    def list_conversations(self) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, COUNT(m.id) AS message_count
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def create_conversation(self, title: str = "New conversation", agent_id: str = "general") -> dict[str, Any]:
        now = _now()
        cid = _uid("conv")
        with _LOCK, self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, title, agent_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (cid, title.strip() or "New conversation", agent_id, now, now),
            )
        return {"id": cid, "title": title.strip() or "New conversation", "agent_id": agent_id, "created_at": now, "updated_at": now, "message_count": 0}

    def list_messages(self, conversation_id: str) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["tool_calls"] = json.loads(item.pop("tool_calls_json", "[]") or "[]")
            result.append(item)
        return result

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        agent_id: str | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        now = _now()
        mid = _uid("msg")
        with _LOCK, self._connect() as conn:
            if not conn.execute("SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)).fetchone():
                conn.execute(
                    "INSERT INTO conversations (id, title, agent_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (conversation_id, content[:42] or "Conversation", agent_id or "general", now, now),
                )
            conn.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, agent_id, tool_calls_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (mid, conversation_id, role, content, agent_id, json.dumps(tool_calls or []), now),
            )
            conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
        return {
            "id": mid,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "agent_id": agent_id,
            "tool_calls": tool_calls or [],
            "created_at": now,
        }

    # ── Workflows ─────────────────────────────────────────────────────────────
    def _decode_workflow(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["is_template"] = bool(d["is_template"])
        d["ask_before_publishing"] = bool(d["ask_before_publishing"])
        d["enabled"] = bool(d["enabled"])
        d["nodes"] = json.loads(d.pop("nodes_json", "[]") or "[]")
        d["edges"] = json.loads(d.pop("edges_json", "[]") or "[]")
        return d

    def list_workflows(self) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT * FROM workflows ORDER BY is_template DESC, updated_at DESC").fetchall()
        return [self._decode_workflow(r) for r in rows]

    def get_workflow(self, workflow_id: str) -> dict[str, Any] | None:
        with _LOCK, self._connect() as conn:
            row = conn.execute("SELECT * FROM workflows WHERE id = ?", (workflow_id,)).fetchone()
        return self._decode_workflow(row) if row else None

    def save_workflow(self, data: dict[str, Any]) -> dict[str, Any]:
        now = _now()
        wid = data.get("id") or _uid("wf")
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workflows
                (id, name, description, category, is_template, ask_before_publishing,
                 schedule_cron, enabled, nodes_json, edges_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    description=excluded.description,
                    category=excluded.category,
                    is_template=excluded.is_template,
                    ask_before_publishing=excluded.ask_before_publishing,
                    schedule_cron=excluded.schedule_cron,
                    enabled=excluded.enabled,
                    nodes_json=excluded.nodes_json,
                    edges_json=excluded.edges_json,
                    updated_at=excluded.updated_at
                """,
                (
                    wid,
                    data.get("name") or "Untitled workflow",
                    data.get("description") or "",
                    data.get("category") or "automation",
                    1 if data.get("is_template") else 0,
                    1 if data.get("ask_before_publishing", True) else 0,
                    data.get("schedule_cron") or "",
                    1 if data.get("enabled", True) else 0,
                    json.dumps(data.get("nodes") or []),
                    json.dumps(data.get("edges") or []),
                    now,
                    now,
                ),
            )
        saved = self.get_workflow(wid)
        assert saved is not None
        return saved

    def delete_workflow(self, workflow_id: str) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM workflows WHERE id = ?", (workflow_id,))
        return cur.rowcount > 0

    def record_workflow_run(self, run: dict[str, Any]) -> dict[str, Any]:
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workflow_runs
                (id, workflow_id, workflow_name, status, current_node_id, log_json, output_summary, started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    current_node_id=excluded.current_node_id,
                    log_json=excluded.log_json,
                    output_summary=excluded.output_summary,
                    finished_at=excluded.finished_at
                """,
                (
                    run["id"],
                    run["workflow_id"],
                    run["workflow_name"],
                    run["status"],
                    run.get("current_node_id"),
                    json.dumps(run.get("log") or []),
                    run.get("output_summary") or "",
                    run["started_at"],
                    run.get("finished_at"),
                ),
            )
            conn.execute(
                "UPDATE workflows SET last_run_at = ?, last_status = ?, updated_at = ? WHERE id = ?",
                (run["started_at"], run["status"], _now(), run["workflow_id"]),
            )
        return run

    def list_workflow_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT * FROM workflow_runs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["log"] = json.loads(d.pop("log_json", "[]") or "[]")
            out.append(d)
        return out

    # ── Approvals ─────────────────────────────────────────────────────────────
    def create_approval(self, kind: str, title: str, summary: str, target: str = "", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        now = _now()
        aid = _uid("appr")
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO approvals (id, kind, title, summary, target, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (aid, kind, title, summary, target, json.dumps(payload or {}), now),
            )
        return {"id": aid, "kind": kind, "title": title, "summary": summary, "target": target, "payload": payload or {}, "status": "pending", "created_at": now, "resolved_at": None}

    def list_approvals(self, status: str | None = "pending") -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            if status:
                rows = conn.execute("SELECT * FROM approvals WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM approvals ORDER BY created_at DESC LIMIT 50").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
            out.append(d)
        return out

    def resolve_approval(self, approval_id: str, approved: bool) -> dict[str, Any] | None:
        now = _now()
        new_status = "approved" if approved else "denied"
        with _LOCK, self._connect() as conn:
            conn.execute("UPDATE approvals SET status = ?, resolved_at = ? WHERE id = ?", (new_status, now, approval_id))
            row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
        return d

    # ── Activity ──────────────────────────────────────────────────────────────
    def log_activity(self, category: str, source: str, title: str, detail: str = "", status: str = "ok") -> dict[str, Any]:
        now = _now()
        aid = _uid("act")
        with _LOCK, self._connect() as conn:
            conn.execute(
                "INSERT INTO activity (id, category, source, title, detail, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (aid, category, source, title, detail, status, now),
            )
        return {"id": aid, "category": category, "source": source, "title": title, "detail": detail, "status": status, "created_at": now}

    def list_activity(self, limit: int = 60) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT * FROM activity ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ── Files ─────────────────────────────────────────────────────────────────
    def register_file(self, name: str, mime_type: str, size_bytes: int, stored_path: str, summary: str = "", tags: list[str] | None = None) -> dict[str, Any]:
        now = _now()
        fid = _uid("file")
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO files (id, name, mime_type, size_bytes, stored_path, summary, tags_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (fid, name, mime_type, size_bytes, stored_path, summary, json.dumps(tags or []), now),
            )
        return {"id": fid, "name": name, "mime_type": mime_type, "size_bytes": size_bytes, "stored_path": stored_path, "summary": summary, "tags": tags or [], "created_at": now}

    def list_files(self) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT * FROM files ORDER BY created_at DESC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
            out.append(d)
        return out

    def delete_file(self, file_id: str) -> dict[str, Any] | None:
        with _LOCK, self._connect() as conn:
            row = conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
        return dict(row)

    # ── Connections & MCP ─────────────────────────────────────────────────────
    def get_connection_states(self) -> dict[str, dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT * FROM connection_state").fetchall()
        out: dict[str, dict[str, Any]] = {}
        for r in rows:
            d = dict(r)
            d["config"] = json.loads(d.pop("config_json", "{}") or "{}")
            out[d["app_id"]] = d
        return out

    def set_connection_state(
        self,
        app_id: str,
        status: str,
        item_count: int = 0,
        account_label: str = "",
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = _now()
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO connection_state (app_id, status, item_count, account_label, last_synced_at, config_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(app_id) DO UPDATE SET
                    status=excluded.status,
                    item_count=excluded.item_count,
                    account_label=excluded.account_label,
                    last_synced_at=excluded.last_synced_at,
                    config_json=excluded.config_json
                """,
                (app_id, status, item_count, account_label, now, json.dumps(config or {})),
            )
        return {
            "app_id": app_id,
            "status": status,
            "item_count": item_count,
            "account_label": account_label,
            "last_synced_at": now,
            "config": config or {},
        }

    def list_mcp_servers(self) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT * FROM mcp_servers ORDER BY created_at DESC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["enabled"] = bool(d["enabled"])
            d["args"] = json.loads(d.pop("args_json", "[]") or "[]")
            out.append(d)
        return out

    def add_mcp_server(self, name: str, transport: str, command_or_url: str, args: list[str] | None = None) -> dict[str, Any]:
        now = _now()
        sid = _uid("mcp")
        with _LOCK, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mcp_servers (id, name, transport, command_or_url, args_json, enabled, status, created_at)
                VALUES (?, ?, ?, ?, ?, 1, 'configured', ?)
                """,
                (sid, name, transport, command_or_url, json.dumps(args or []), now),
            )
        return {
            "id": sid,
            "name": name,
            "transport": transport,
            "command_or_url": command_or_url,
            "args": args or [],
            "enabled": True,
            "status": "configured",
            "tool_count": 0,
            "last_checked_at": None,
            "created_at": now,
        }

    def delete_mcp_server(self, server_id: str) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM mcp_servers WHERE id = ?", (server_id,))
        return cur.rowcount > 0

    # ── Analytics summary ─────────────────────────────────────────────────────
    def metrics_summary(self) -> dict[str, Any]:
        with _LOCK, self._connect() as conn:
            conv_count = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
            msg_count = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            wf_count = conn.execute("SELECT COUNT(*) FROM workflows").fetchone()[0]
            run_count = conn.execute("SELECT COUNT(*) FROM workflow_runs").fetchone()[0]
            file_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            pending_approvals = conn.execute("SELECT COUNT(*) FROM approvals WHERE status = 'pending'").fetchone()[0]
            mcp_count = conn.execute("SELECT COUNT(*) FROM mcp_servers WHERE enabled = 1").fetchone()[0]
            conn_active = conn.execute("SELECT COUNT(*) FROM connection_state WHERE status = 'connected'").fetchone()[0]
        return {
            "conversations": conv_count,
            "messages": msg_count,
            "workflows": wf_count,
            "workflow_runs": run_count,
            "files": file_count,
            "pending_approvals": pending_approvals,
            "mcp_servers": mcp_count,
            "active_connections": conn_active,
        }
