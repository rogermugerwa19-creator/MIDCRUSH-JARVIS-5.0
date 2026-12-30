# MIDCRUSH JARVIS 5.0 — Reference-Matched Hybrid Design

**Date:** 2026-12-30  
**Status:** Awaiting user approval  
**Reference:** The YouTube JARVIS demonstration supplied by the user: “Build Your Own JARVIS AI 🤖 | Connect 150+ Apps, Voice Control & Automate Everything!”

## 1. Intent

Build MIDCRUSH JARVIS 5.0 as a close, original implementation of the product experience demonstrated in the supplied video. The reference is the product target: its futuristic assistant dashboard, voice-first interaction, agent/workflow concepts, app-connection hub, and task monitoring should shape the result. This is not a request for a generic chatbot with a decorative orb.

The key substitution is the AI provider: **Google Gemini must provide both the reasoning/assistant intelligence and the real-time voice experience.** The user explicitly wants Gemini API as the brain and Gemini Live as the voice system. Do not substitute another LLM or local LLM.

The selected platform is **Hybrid**: a browser-based dashboard plus a small Windows companion on the user's Windows PC for local computer interaction.

## 2. Goals

1. Recreate the reference's overall visual language and product structure as closely as practical with original implementation and assets:
   - Futuristic dashboard with a prominent animated JARVIS orb/voice visualizer.
   - Overview area for assistant status, agents, recent activity, and tasks.
   - Agent views and a neural/activity visualization.
   - Workflow builder for connecting triggers, AI decisions, and actions.
   - Connections hub for external apps and services.
   - Task monitoring, activity logs, and conversation history.
   - Dark and light appearance modes.
2. Use Gemini as the single AI brain for chat, planning, tool selection, and agent reasoning.
3. Use Gemini Live for natural, low-latency voice input and spoken responses, including interruption/turn-taking where supported by the chosen model.
4. Allow voice or text requests to invoke approved integrations and supported Windows actions.
5. Provide a connection architecture that can grow toward the reference's broad app catalogue. Integrations must be genuine, individually implemented and authorized; do not present non-working mock connectors as operational.
6. Make the browser dashboard and Windows companion work together securely on the same Windows PC.
7. Keep the design modular so more connectors, agents, and workflows can be added without replacing the core.

## 3. Non-goals for the first milestone

- Do not replace Gemini with OpenAI, Claude, or a local model.
- Do not claim that 150+ integrations are already connected. Build a connector framework and add real providers in stages.
- Do not depend on a locally hosted language model or GPU; the user's current Windows PC has 16 GB RAM and Intel graphics.
- Do not promise that every Windows application can be automated. Support is limited by the controls and accessibility interfaces each app exposes.
- Do not copy private source code, proprietary assets, or exact media from the video. Recreate the visible design and demonstrated product behaviors with original code and visuals.
- Do not add unattended access to sensitive accounts or destructive system operations.

## 4. Approaches considered

### A. Browser-only application
A web dashboard would reproduce the reference's service/integration experience with the least installation, but browser security limits direct Windows application and desktop control.

### B. Native Windows-only application
A desktop app would provide stronger local computer interaction, but it would be a less natural fit for the reference's web-style integrations dashboard and multi-service hub.

### C. Hybrid — selected
A browser dashboard provides the reference-style interface and service integrations. A small Windows companion provides a controlled local bridge for supported desktop actions. This preserves the reference's web dashboard feel while enabling Windows control. The user selected this approach.

## 5. Product experience

### 5.1 Main dashboard
The landing view should feel like the reference: dark futuristic styling by default, a central animated orb/voice state, clear navigation, assistant status, and a useful overview of current tasks and activity. A light theme is also available.

### 5.2 Voice and conversation
The user can start a voice session, speak naturally, interrupt where supported, and hear Gemini-generated speech. Text chat remains available. Show connection state, microphone state, and understandable errors. Voice is powered by Gemini Live; no separate third-party voice engine is the default.

### 5.3 Agents
Expose named task-focused agents/roles in the UI (for example, research, workflow, and desktop assistance). These are orchestrated capabilities using the same Gemini brain and tools, not separate third-party LLMs. Display their current state and task history.

### 5.4 Workflow builder
Provide a visual workflow canvas for arranging triggers, conditions, Gemini reasoning steps, approvals, and actions. Users can save and run workflows, inspect execution steps, and pause or cancel runs. Risky or externally visible actions must pause for confirmation.

### 5.5 Connections hub
Provide a catalog and connection status for supported services. The design should accommodate the integrations showcased in the reference (such as Google services, Notion, and social platforms) and expand incrementally. Each connector must have clear authorization, permissions, connection health, and disconnect controls. A connector is labelled available only when its real integration is implemented and configured.

### 5.6 Task center and history
Show active, queued, completed, failed, and approval-needed tasks; include timestamps, step-level progress, and useful error messages. Store conversation and task history locally or in a secured application data store, with controls to clear it.

### 5.7 Windows companion
A small Windows process runs only when installed and paired with the dashboard. It exposes a narrow, documented set of capabilities such as listing/opening supported applications and interacting with supported UI elements. It must not expose an unauthenticated general-purpose command shell.

## 6. Architecture

- **Dashboard:** Next.js App Router + TypeScript.
- **AI orchestration:** server-side Gemini integration using the official Google Gen AI SDK.
- **Live voice:** Gemini Live API. Prefer a short-lived, constrained credential flow when supported by the selected API/model; otherwise use a server-mediated connection. Never put a permanent Gemini API key in browser code.
- **Server/API:** Next.js Route Handlers for session setup, tool validation, integrations, and task state.
- **Windows companion:** Python-based Windows process with a small, authenticated local API. Use Windows accessibility/UI automation interfaces for supported controls.
- **Data:** SQLite for local-first preferences, tasks, and conversation metadata in the first milestone; connector credentials must be stored securely and never committed.
- **Connector layer:** typed provider adapters with explicit scopes, authorization, error handling, and connection health.
- **Workflow engine:** typed workflow definitions with durable task state, step logs, pause/resume/cancel, and approval gates.

Exact Gemini Live model IDs and authentication support must be checked against the current Google model/API documentation and the user's API access before implementation. Model names must be configuration, not stale hard-coded assumptions.

## 7. Security and approval rules

- Keep the permanent Gemini API key server-side and out of Git history, browser bundles, logs, and screenshots.
- Use short-lived, narrowly scoped voice credentials or a server-mediated path when supported.
- Pair the Windows companion with the local dashboard using a per-install secret; bind local control to loopback and validate every request.
- Allowlist desktop capabilities. Do not accept arbitrary shell commands from model output.
- Require explicit user confirmation before deleting or overwriting files, sending messages, publishing content, making purchases/payments, changing account/security settings, or performing other irreversible or externally visible actions.
- Ask for only the permissions a connector needs; allow the user to disconnect it.
- Keep an audit trail of requested action, approval, execution result, and error.
- Provide pause/stop controls for running tasks and an obvious way to disable the companion.

## 8. Constraints and open implementation choices

- The user's target machine is Windows with 16 GB RAM and Intel graphics; heavy local inference is out of scope.
- Internet access is required for Gemini API and cloud integrations.
- Gemini Live availability, model choice, usage limits, and pricing depend on the current API offering and the user's Google AI project.
- Each external integration may require separate OAuth setup, API permissions, verification, and service-specific implementation.
- Windows automation reliability varies by application and UI accessibility support.
- The reference video describes broad integrations and automation; implementation should be phased while keeping the full product direction intact.

## 9. Delivery direction

Build in independently testable milestones:

1. Reference-style dashboard shell, theme, navigation, orb/voice states, and app layout.
2. Gemini text reasoning and Gemini Live voice connection with secure server-side credentials.
3. Task/agent orchestration and a useful task center with approval flow.
4. Windows companion pairing and a small safe set of desktop capabilities.
5. Workflow builder and execution engine.
6. Real connectors, added provider-by-provider, then expansion of the integration catalogue.

The first milestone is not considered complete merely because the dashboard looks right: Gemini chat/voice, task execution, approval handling, and the Windows bridge must be proven with tests and a real end-to-end run before they are described as working.

## 10. Approval requested

Please review this design and confirm that it captures the intended product: the JARVIS experience from the supplied video, implemented as a hybrid web dashboard plus Windows companion, with Gemini as both the AI brain and voice system. No application scaffolding or product code should be added until this design is approved.
