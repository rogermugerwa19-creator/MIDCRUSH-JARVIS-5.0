"""Local-only FastAPI + WebSocket sidecar server for MIDCRUSH-JARVIS 5.0."""
from __future__ import annotations

import asyncio
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from bridge.agents_hub import AgentsHub
from bridge.connectors import ConnectionsManager
from bridge.database import UPLOADS_DIR, LocalDatabase
from bridge.event_bus import bus
from bridge.executor import execute_os_action
from bridge.os_bridge import get_preserved_capabilities, get_system_telemetry
from bridge.workflows import WorkflowRunner

BRIDGE_TOKEN = os.environ.get("JARVIS_BRIDGE_TOKEN", "").strip()

db = LocalDatabase()
agents_hub = AgentsHub()
connections = ConnectionsManager(db)
workflow_runner = WorkflowRunner(db, agents_hub)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bus.bind_loop(asyncio.get_running_loop())
    poll_sec = int(db.get_settings().get("poll_interval_seconds", 30) or 30)
    connections.sync_all()
    connections.start_poller(poll_sec)
    db.log_activity("system", "bridge", "JARVIS 5.0 engine online", f"Polling every {poll_sec}s", "ok")
    yield
    connections.stop_poller()


app = FastAPI(
    title="MIDCRUSH-JARVIS 5.0 Engine Bridge",
    version="5.0.0",
    lifespan=lifespan,
)

# Restrict CORS to local dev & Tauri WebView2 origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:1420",
        "http://127.0.0.1:1420",
        "tauri://localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic models ───────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    conversation_id: str = "conv_welcome"
    content: str = Field(..., min_length=1, max_length=16000)
    agent_id: str = "general"


class NewConversationRequest(BaseModel):
    title: str = "New conversation"
    agent_id: str = "general"


class WorkflowPayload(BaseModel):
    id: str | None = None
    name: str = "Untitled workflow"
    description: str = ""
    category: str = "automation"
    is_template: bool = False
    ask_before_publishing: bool = True
    schedule_cron: str = ""
    enabled: bool = True
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)


class ApprovalResolveRequest(BaseModel):
    approved: bool


class ConnectRequest(BaseModel):
    account_label: str = ""


class McpServerRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    transport: str = "stdio"
    command_or_url: str = Field(..., min_length=1, max_length=500)
    args: list[str] = Field(default_factory=list)


class SettingsUpdateRequest(BaseModel):
    updates: dict[str, Any] = Field(default_factory=dict)


class OsCommandRequest(BaseModel):
    action: str
    target: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


# ── Health & Overview ─────────────────────────────────────────────────────────
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": "5.0.0",
        "auth_required": bool(BRIDGE_TOKEN),
        "timestamp": time.time(),
    }


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    settings = db.get_settings()
    return {
        "greeting_name": settings.get("user_greeting_name", "Operator"),
        "agents": agents_hub.list_agents(),
        "network": connections.network_graph_snapshot(),
        "metrics": db.metrics_summary(),
        "telemetry": get_system_telemetry(),
        "capabilities": get_preserved_capabilities(),
        "pending_approvals": db.list_approvals("pending"),
        "settings": settings,
    }


# ── Agents ────────────────────────────────────────────────────────────────────
@app.get("/api/agents")
def list_agents() -> list[dict[str, Any]]:
    return agents_hub.list_agents()


# ── Network Graph & Connections (150+ Apps) ───────────────────────────────────
@app.get("/api/network")
def network_snapshot() -> dict[str, Any]:
    return connections.network_graph_snapshot()


@app.get("/api/connections")
def list_connections(search: str = Query(""), category: str = Query("")) -> dict[str, Any]:
    return {
        "categories": connections.categories(),
        "apps": connections.list_apps(search=search, category=category),
        "mcp_servers": db.list_mcp_servers(),
        "total_catalog": len(connections.list_apps()),
    }


@app.post("/api/connections/sync")
def sync_connections() -> dict[str, Any]:
    snapshot = connections.sync_all()
    db.log_activity("sync", "connections", "Synced connected apps", f"{snapshot['active_links']}/{snapshot['total_links']} core links active", "ok")
    return snapshot


@app.post("/api/connections/{app_id}/connect")
def connect_app(app_id: str, body: ConnectRequest) -> dict[str, Any]:
    try:
        return connections.connect(app_id, account_label=body.account_label)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/connections/{app_id}/disconnect")
def disconnect_app(app_id: str) -> dict[str, Any]:
    try:
        return connections.disconnect(app_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ── MCP Servers ───────────────────────────────────────────────────────────────
@app.get("/api/mcp")
def list_mcp() -> list[dict[str, Any]]:
    return db.list_mcp_servers()


@app.post("/api/mcp")
def add_mcp(body: McpServerRequest) -> dict[str, Any]:
    server = db.add_mcp_server(body.name, body.transport, body.command_or_url, body.args)
    db.log_activity("mcp", server["id"], f"Added MCP server: {body.name}", f"{body.transport} · {body.command_or_url}", "ok")
    bus.publish("mcp.updated", server)
    return server


@app.delete("/api/mcp/{server_id}")
def delete_mcp(server_id: str) -> dict[str, bool]:
    ok = db.delete_mcp_server(server_id)
    if not ok:
        raise HTTPException(status_code=404, detail="MCP server not found")
    return {"deleted": True}


# ── Conversations & Assistant Chat ────────────────────────────────────────────
@app.get("/api/conversations")
def list_conversations() -> list[dict[str, Any]]:
    return db.list_conversations()


@app.post("/api/conversations")
def create_conversation(body: NewConversationRequest) -> dict[str, Any]:
    conv = db.create_conversation(body.title, body.agent_id)
    bus.publish("conversation.created", conv)
    return conv


@app.get("/api/conversations/{conversation_id}/messages")
def list_messages(conversation_id: str) -> list[dict[str, Any]]:
    return db.list_messages(conversation_id)


def _generate_assistant_reply(user_text: str, agent_id: str) -> tuple[str, list[dict[str, Any]]]:
    """Use configured core.gemini provider when available; otherwise return structured local guidance."""
    tool_calls: list[dict[str, Any]] = []
    lowered = user_text.lower()

    if any(k in lowered for k in ("gmail", "email", "inbox", "draft")):
        bus.publish("network.pulse", {"app_id": "gmail", "label": "Gmail check"})
        tool_calls.append({"tool": "gmail_control", "status": "ready", "note": "Configure Google OAuth in Connections to live-sync."})
    if any(k in lowered for k in ("calendar", "schedule", "meeting", "event")):
        bus.publish("network.pulse", {"app_id": "google_calendar", "label": "Calendar check"})
        tool_calls.append({"tool": "calendar_control", "status": "ready", "note": "Calendar plugin preserved from MIDCRUSH-JARVIS."})
    if any(k in lowered for k in ("window", "minimise", "minimize", "maximise", "maximize", "snap", "open ", "close ")):
        bus.publish("network.pulse", {"app_id": "windows_os", "label": "Windows OS"})
        tool_calls.append({"tool": "window_control", "status": "ready", "note": "Accessibility-first Windows controller ready."})
    if any(k in lowered for k in ("instagram", "linkedin", "post", "publish")):
        bus.publish("network.pulse", {"app_id": "instagram", "label": "Publisher"})
        tool_calls.append({"tool": "publisher", "status": "approval_required", "note": "Ask before publishing gate is active."})
    if any(k in lowered for k in ("search", "research", "find ", "summary", "summarize")):
        bus.publish("network.pulse", {"app_id": "web_search", "label": "Web Research"})
        tool_calls.append({"tool": "research_agent", "status": "ready", "note": "Verified page fetcher armed."})

    # Attempt real Gemini inference if configured
    try:
        from core import gemini as core_gemini  # type: ignore

        text = core_gemini.text(user_text, tier=core_gemini.FAST)
        if text:
            return text, tool_calls
    except Exception:
        pass

    net = connections.network_graph_snapshot()
    caps = get_preserved_capabilities()
    reply = (
        f"Received by **{agent_id}** agent. "
        f"Local engine status: **{net['active_links']}/{net['total_links']}** core network links live, "
        f"**{caps['actions_count']}** Windows/OS actions and **{caps['plugins_count']}** native plugins preserved.\n\n"
    )
    if tool_calls:
        names = ", ".join(f"`{t['tool']}`" for t in tool_calls)
        reply += f"Matched tools: {names}. "
    reply += "Add your Gemini or OpenAI API key in **Account → AI Providers** to enable full live LLM reasoning and streaming voice."
    return reply, tool_calls


@app.post("/api/chat")
def chat(body: ChatRequest) -> dict[str, Any]:
    agents_hub.set_status(body.agent_id, "working", body.content[:60])
    user_msg = db.add_message(body.conversation_id, "user", body.content, agent_id=body.agent_id)
    bus.publish("message.created", user_msg)

    reply_text, tool_calls = _generate_assistant_reply(body.content, body.agent_id)
    assistant_msg = db.add_message(
        body.conversation_id,
        "assistant",
        reply_text,
        agent_id=body.agent_id,
        tool_calls=tool_calls,
    )
    agents_hub.set_status(body.agent_id, "ready", "")
    db.log_activity("chat", body.agent_id, f"Responded in {body.conversation_id}", body.content[:80], "ok")
    bus.publish("message.created", assistant_msg)
    return {"user": user_msg, "assistant": assistant_msg}


# ── Workflows ─────────────────────────────────────────────────────────────────
@app.get("/api/workflows")
def list_workflows() -> dict[str, Any]:
    return {
        "workflows": db.list_workflows(),
        "runs": db.list_workflow_runs(limit=20),
    }


@app.post("/api/workflows")
def save_workflow(body: WorkflowPayload) -> dict[str, Any]:
    saved = db.save_workflow(body.model_dump())
    db.log_activity("workflow", saved["id"], f"Saved workflow: {saved['name']}", f"{len(saved['nodes'])} nodes", "ok")
    bus.publish("workflow.saved", saved)
    return saved


@app.delete("/api/workflows/{workflow_id}")
def delete_workflow(workflow_id: str) -> dict[str, bool]:
    if not db.delete_workflow(workflow_id):
        raise HTTPException(status_code=404, detail="Workflow not found")
    return {"deleted": True}


@app.post("/api/workflows/{workflow_id}/run")
def run_workflow(workflow_id: str) -> dict[str, Any]:
    try:
        return workflow_runner.start_run(workflow_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ── Approvals ─────────────────────────────────────────────────────────────────
@app.get("/api/approvals")
def list_approvals(status: str = Query("pending")) -> list[dict[str, Any]]:
    return db.list_approvals(status=None if status == "all" else status)


@app.post("/api/approvals/{approval_id}/resolve")
def resolve_approval(approval_id: str, body: ApprovalResolveRequest) -> dict[str, Any]:
    resolved = db.resolve_approval(approval_id, body.approved)
    if not resolved:
        raise HTTPException(status_code=404, detail="Approval not found")
    verdict = "Approved" if body.approved else "Denied"
    db.log_activity("approval", approval_id, f"{verdict}: {resolved['title']}", resolved["target"], "ok" if body.approved else "warn")

    execution_result: dict[str, Any] | None = None
    payload = resolved.get("payload") or {}
    kind = resolved.get("kind")

    if kind == "os_action" and body.approved:
        execution_result = execute_os_action(
            str(payload.get("action") or resolved.get("target") or ""),
            target=str(payload.get("target") or ""),
            params=payload.get("params") if isinstance(payload.get("params"), dict) else None,
        )
        db.log_activity(
            "os",
            execution_result["action"],
            f"Executed {execution_result['action']}",
            execution_result["result"][:220],
            "ok" if execution_result["ok"] else "warn",
        )
        bus.publish("os.action.result", execution_result)
    elif kind == "workflow_publish":
        run_id = str(payload.get("run_id") or "")
        wf_id = str(payload.get("workflow_id") or "")
        node_id = str(payload.get("node_id") or "")
        if run_id and wf_id:
            workflow_runner.resume_after_approval(run_id, wf_id, node_id, body.approved)

    bus.publish("approval.resolved", {**resolved, "execution": execution_result})
    # Reset waiting agents back to ready
    for agent in agents_hub.list_agents():
        if agent["status"] == "waiting":
            agents_hub.set_status(agent["id"], "ready", "")
    return {**resolved, "execution": execution_result}


# ── Files Vault ───────────────────────────────────────────────────────────────
@app.get("/api/files")
def list_files() -> list[dict[str, Any]]:
    return db.list_files()


@app.post("/api/files/upload")
async def upload_file(file: UploadFile = File(...)) -> dict[str, Any]:
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", file.filename or "upload.bin")[:120]
    target = UPLOADS_DIR / f"{int(time.time())}_{safe_name}"
    raw = await file.read()
    if len(raw) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB limit")
    target.write_bytes(raw)
    record = db.register_file(
        name=file.filename or safe_name,
        mime_type=file.content_type or "application/octet-stream",
        size_bytes=len(raw),
        stored_path=str(target),
        summary=f"Uploaded ({len(raw)} bytes) — ready for agents & workflows",
        tags=["uploaded"],
    )
    db.log_activity("file", record["id"], f"Uploaded file: {record['name']}", f"{len(raw)} bytes", "ok")
    bus.publish("file.uploaded", record)
    connections.sync_all()
    return record


@app.delete("/api/files/{file_id}")
def delete_file(file_id: str) -> dict[str, bool]:
    rec = db.delete_file(file_id)
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    try:
        Path(rec["stored_path"]).unlink(missing_ok=True)
    except Exception:
        pass
    connections.sync_all()
    return {"deleted": True}


# ── OS Control, Telemetry, Activity & Settings ────────────────────────────────
@app.get("/api/system/telemetry")
def telemetry() -> dict[str, Any]:
    return get_system_telemetry()


@app.get("/api/system/capabilities")
def capabilities() -> dict[str, Any]:
    return get_preserved_capabilities()


@app.post("/api/system/action")
def os_action(body: OsCommandRequest) -> dict[str, Any]:
    """Safe endpoint exposing preserved desktop actions behind approval gating."""
    approval = db.create_approval(
        kind="os_action",
        title=f"Desktop Action: {body.action}",
        summary=f"Requested `{body.action}` on target `{body.target or 'active window'}`. Confirm before executing.",
        target=body.target or body.action,
        payload=body.model_dump(),
    )
    bus.publish("approval.requested", approval)
    bus.publish("network.pulse", {"app_id": "windows_os", "label": body.action})
    db.log_activity("os", body.action, f"Queued OS action: {body.action}", body.target or "active window", "waiting")
    return {"status": "approval_required", "approval": approval}


@app.get("/api/activity")
def activity(limit: int = Query(60, ge=1, le=200)) -> list[dict[str, Any]]:
    return db.list_activity(limit=limit)


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return db.get_settings()


@app.patch("/api/settings")
def update_settings(body: SettingsUpdateRequest) -> dict[str, Any]:
    updated = db.update_settings(body.updates)
    bus.publish("settings.updated", updated)
    return updated


class ProviderKeysRequest(BaseModel):
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    composio_api_key: str | None = None
    browserbase_api_key: str | None = None
    supabase_url: str | None = None
    supabase_anon_key: str | None = None


def _provider_key_status() -> dict[str, Any]:
    """Return masked configuration status ONLY — never return raw secret values."""
    status = {
        "gemini": False,
        "openai": False,
        "composio": False,
        "browserbase": False,
        "supabase": False,
        "dpapi_available": False,
    }
    try:
        from core import secretstore  # type: ignore
        from memory import config_manager  # type: ignore

        status["dpapi_available"] = bool(secretstore.available())
        status["gemini"] = bool(config_manager.get_gemini_key())
        status["openai"] = bool((config_manager.get_provider_config("openai") or {}).get("api_key"))
        status["composio"] = bool(config_manager.get_plugin_setting("composio", "api_key", ""))
        status["browserbase"] = bool(config_manager.get_plugin_setting("browserbase", "api_key", ""))
        status["supabase"] = bool(
            config_manager.get_plugin_setting("supabase", "url", "")
            and config_manager.get_plugin_setting("supabase", "anon_key", "")
        )
    except Exception:
        pass
    return status


@app.get("/api/providers/keys")
def get_provider_keys_status() -> dict[str, Any]:
    return _provider_key_status()


@app.post("/api/providers/keys")
def save_provider_keys(body: ProviderKeysRequest) -> dict[str, Any]:
    from memory import config_manager  # type: ignore

    saved: list[str] = []
    if body.gemini_api_key and body.gemini_api_key.strip():
        config_manager.save_api_keys(body.gemini_api_key.strip())
        saved.append("gemini")
    if body.openai_api_key and body.openai_api_key.strip():
        config_manager.save_provider_config("openai", {"api_key": body.openai_api_key.strip()})
        saved.append("openai")
    if body.composio_api_key and body.composio_api_key.strip():
        config_manager.save_plugin_config("composio", {"api_key": body.composio_api_key.strip()})
        saved.append("composio")
    if body.browserbase_api_key and body.browserbase_api_key.strip():
        config_manager.save_plugin_config("browserbase", {"api_key": body.browserbase_api_key.strip()})
        saved.append("browserbase")
    if body.supabase_url is not None or body.supabase_anon_key is not None:
        updates: dict[str, str] = {}
        if body.supabase_url and body.supabase_url.strip():
            updates["url"] = body.supabase_url.strip()
        if body.supabase_anon_key and body.supabase_anon_key.strip():
            updates["anon_key"] = body.supabase_anon_key.strip()
        if updates:
            config_manager.save_plugin_config("supabase", updates)
            saved.append("supabase")

    if saved:
        db.log_activity("security", "secretstore", "Updated encrypted provider keys", ", ".join(saved), "ok")
    return {"saved": saved, "status": _provider_key_status()}


# ── WebSocket Live Stream ─────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    queue = bus.subscribe()
    try:
        # Send initial snapshot on connect
        await ws.send_json(
            {
                "type": "snapshot",
                "payload": {
                    "agents": agents_hub.list_agents(),
                    "network": connections.network_graph_snapshot(),
                    "metrics": db.metrics_summary(),
                    "telemetry": get_system_telemetry(),
                    "pending_approvals": db.list_approvals("pending"),
                },
                "timestamp": time.time(),
            }
        )
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=20.0)
                await ws.send_json(event)
            except asyncio.TimeoutError:
                await ws.send_json({"type": "heartbeat", "payload": get_system_telemetry(), "timestamp": time.time()})
    except WebSocketDisconnect:
        pass
    finally:
        bus.unsubscribe(queue)
