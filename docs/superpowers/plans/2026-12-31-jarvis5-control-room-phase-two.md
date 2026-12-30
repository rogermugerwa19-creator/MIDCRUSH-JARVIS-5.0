# MIDCRUSH JARVIS 5.0 — Phase Two Control-Room Plan

**Date:** 2026-12-31  
**Branch:** `design/jarvis5-gemini-hybrid`  
**Status:** Planned; first-release verification remains a separate gate.

## Goal

Bring the Agents, Workflows, and Connections destinations closer to the supplied JARVIS reference video. These pages must use live application state where it exists and clearly distinguish configuration, pairing, drafts, and planned integrations. Do not imply that an external service or workflow engine is connected when it is not.

## Product rules

1. Gemini Developer API remains the reasoning brain; Gemini Live remains the real-time voice system.
2. The Windows companion remains the only desktop bridge in this phase. Its allowlist is still Notepad, Calculator, and the default browser.
3. Every action that opens a local application must still use the user's explicit browser confirmation and the companion token. Workflow drafts do not bypass that path.
4. Unknown actions, shell commands, arbitrary paths, and unregistered external tools remain blocked.
5. Third-party providers must be labeled as planned until their real OAuth/API connector and permission flow exists. Do not fill the screen with invented connection statuses.
6. Workflow authoring in this phase stores drafts only. Execution remains disabled until a separately tested workflow engine exists.

## Task 7 — Live agent overview and activity graph

**Files:**
- Create: `src/features/agents/AgentOverview.tsx`
- Create: `src/features/agents/AgentCard.tsx`
- Create: `src/features/agents/agent-state.ts`
- Create: `src/features/agents/agent-state.test.ts`
- Modify: `src/app/(dashboard)/agents/page.tsx`
- Modify: `src/app/globals.css`
- Test: `tests/e2e/agent-overview.spec.ts`

**Behavior:**
- Show the actual modules: Gemini reasoning, Gemini Live voice, Windows companion, and task/approval monitor.
- Use runtime configuration and shared companion/task state. Show `Ready`, `Needs setup`, `Paired`, `Offline`, or `Idle` only when grounded in an actual status.
- Render a reference-inspired node/link activity map with CSS/SVG primitives, not fake live telemetry. Nodes visually show which local module participates in a task.
- If a task has no recorded activity, show an idle/empty state.

**Tests:**
- Map each real module status to a stable UI status label.
- Ensure absent Gemini environment configuration is reported as setup required, never as connected.
- Ensure a companion that is not paired remains offline/unpaired.
- Browser test covers visible modules and responsive layout.

## Task 8 — Local workflow draft builder

**Files:**
- Create: `src/features/workflows/workflow-schema.ts`
- Create: `src/features/workflows/workflow-store.ts`
- Create: `src/features/workflows/workflow-store.test.ts`
- Create: `src/features/workflows/WorkflowBuilder.tsx`
- Create: `src/features/workflows/WorkflowCanvas.tsx`
- Modify: `src/app/(dashboard)/workflows/page.tsx`
- Modify: `src/app/globals.css`
- Test: `tests/e2e/workflow-builder.spec.ts`

**Behavior:**
- Users can create, rename, add, remove, and reorder workflow draft steps.
- Initial steps are safe and bounded: manual trigger, ask Gemini, request approval, open one supported app (Notepad, Calculator, or default browser), and finish.
- Saving stores only workflow definitions in versioned browser localStorage; never store the Windows companion token or Gemini API key.
- Workflow status is `Draft`; execution controls are disabled until a separately verified engine is implemented.
- No timers/background schedules, external actions, arbitrary commands, or unapproved actions in this phase.

**Tests:**
- Strictly validate workflow IDs, names, trigger type, node count, order, and allowlisted step payloads.
- Reject unsupported app IDs, extra fields, duplicate node IDs, invalid order, and malformed persisted data.
- Add/remove/reorder step behavior preserves order.
- Browser test creates a draft and confirms it persists on route navigation/refresh without claiming execution.

## Task 9 — Accurate connections hub

**Files:**
- Create: `src/app/api/runtime/status/route.ts`
- Create: `src/app/api/runtime/status/route.test.ts`
- Create: `src/features/connections/ConnectionsHub.tsx`
- Create: `src/features/connections/ConnectionCard.tsx`
- Modify: `src/app/(dashboard)/connections/page.tsx`
- Modify: `src/app/globals.css`
- Test: `tests/e2e/connections-hub.spec.ts`

**Behavior:**
- Return booleans/configuration status only from a no-store route. Never expose API keys, tokens, or secret values.
- Display Gemini Text, Gemini Live, and Windows companion with real state. A configured API key/model means `Configured`, not a promise that a live API request succeeded.
- Display local supported apps only when the companion is paired and has returned its app catalogue.
- Display other provider tiles as `Planned` until a real connector is built and authorized.

**Tests:**
- Assert no secret value is included in runtime status responses.
- Assert unconfigured Gemini state is not represented as connected.
- Assert companion status and supported apps reflect the shared pairing context.
- Browser test checks statuses and responsive cards.

## Verification gate

- Run unit tests and the complete Playwright suite.
- Build the production Next.js application.
- Run companion tests and the moderate-or-higher npm audit.
- Run GitHub Actions on the exact final branch head and inspect job logs.
- Keep this phase unmerged until the user explicitly asks for integration into `main`.

## Deferred beyond Phase Two

- Real Google Workspace/Slack/Notion and additional provider integrations, each with OAuth scopes and user authorization.
- More than three local desktop applications.
- Executable workflow schedules, triggers, retries, and background execution.
- Persistent server-side user accounts, multi-device workflow synchronization, Windows installer/signing, and advanced UIA control.
