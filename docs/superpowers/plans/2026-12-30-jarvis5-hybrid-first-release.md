# JARVIS 5.0 Hybrid First Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the first usable MIDCRUSH JARVIS 5.0 vertical slice: a reference-inspired dashboard, Gemini-powered text and real-time voice, and a safely paired Windows companion that can perform a small allowlisted set of desktop actions.

**Architecture:** A Next.js App Router dashboard runs locally in the browser, with server routes keeping the Gemini API key private. Gemini Live Interactions creates a short-lived, interaction-scoped token on the server and connects the browser through WebRTC. A separate Python/FastAPI Windows companion exposes only authenticated, loopback-bound, allowlisted UI Automation actions.

**Tech Stack:** Next.js App Router, TypeScript, React, Tailwind CSS, Framer Motion, Lucide React, Zod, Vitest, Testing Library, Playwright, Google Gen AI JavaScript SDK (`@google/genai`), Gemini Interactions API, Gemini Live Interactions API, Python 3.11+, FastAPI, Pydantic, pywinauto (UIA backend), pytest, HTTPX.

**Spec:** `docs/superpowers/specs/2026-12-30-jarvis5-reference-gemini-design.md`

## Global Constraints

- Gemini is the only LLM/AI brain in this application; do not add OpenAI, Claude, or a local language model.
- Use Gemini for both reasoning and real-time voice; do not replace Gemini Live with browser SpeechSynthesis or a third-party voice provider as the primary voice system.
- Keep the permanent `GEMINI_API_KEY` server-side; never use a `NEXT_PUBLIC_` prefix or expose it through an API response, client component, logs, or Git.
- Use the current Google Gen AI SDK and the `v1beta` Live Interactions API. The current browser path is WebRTC with interaction-scoped credentials minted by the server.
- Default voice model: `gemini-live-1`, configurable by environment. Google documents it as stable/GA and multilingual; `gemini-live-duplex-1` can be evaluated later as an optional mode, not an always-on default.
- Text model is configured using `GEMINI_TEXT_MODEL`; verify current model availability at implementation time rather than relying on a stale hard-coded model ID.
- Live interactions must set `store: false` unless the user explicitly approves a different storage choice.
- No arbitrary shell/PowerShell execution from Gemini tool calls. The Windows companion must expose allowlisted, typed actions only.
- Bind the Windows companion to loopback only, require an unpredictable pairing credential, validate request origin and content type, and reject unauthenticated requests.
- Confirm before destructive or externally visible actions (deleting/overwriting files, sending messages, publishing, purchases/payments, or changing account/security settings).
- Do not label a connector as connected or operational unless its actual authorization and provider integration work.
- Match the supplied video's product experience with original code and artwork; do not copy proprietary source or video assets.
- Keep all user secrets out of the repository. Commit only `.env.example` placeholders.
- The initial run target is the user's Windows PC. No local LLM or GPU acceleration is required.

## Review Focus

1. Missing/invalid Gemini API key or unavailable model: routes return a safe actionable error without leaking credentials; test in the Gemini configuration and route tasks.
2. Browser refresh, microphone denial, interrupted network, and expired Live token: voice state returns to a recoverable idle/error state and closes media tracks; test in the Live voice task.
3. Companion service stopped, token missing/incorrect, or hostile browser origin: reject access and show disconnected/unpaired state; test in the companion and dashboard pairing tasks.
4. Unsupported Windows app ID, malformed input, or shell metacharacters: reject the action without launching arbitrary commands; test in the desktop action task.
5. Gemini suggests a risky or unsupported tool: reject unknown tools and require approval for sensitive operations; test in the action-policy task.

---

## Repository Layout

Create the following initial structure. Keep responsibilities separated and avoid building the later workflow/connector milestones prematurely.

```text
/
├── src/
│   ├── app/
│   │   ├── (dashboard)/
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx
│   │   │   ├── agents/page.tsx
│   │   │   ├── workflows/page.tsx
│   │   │   ├── connections/page.tsx
│   │   │   ├── tasks/page.tsx
│   │   │   ├── history/page.tsx
│   │   │   └── settings/page.tsx
│   │   └── api/
│   │       ├── health/route.ts
│   │       ├── chat/route.ts
│   │       └── live/session/route.ts
│   ├── components/
│   │   ├── shell/
│   │   ├── orb/
│   │   ├── dashboard/
│   │   └── voice/
│   ├── features/
│   │   ├── chat/
│   │   ├── voice/
│   │   ├── tasks/
│   │   └── companion/
│   └── lib/
│       ├── gemini/
│       ├── contracts/
│       └── actions/
├── companion/
│   ├── jarvis_companion/
│   │   ├── main.py
│   │   ├── api.py
│   │   ├── security.py
│   │   ├── schemas.py
│   │   ├── app_catalog.py
│   │   └── desktop.py
│   └── tests/
├── tests/
│   ├── unit/
│   └── e2e/
├── docs/
│   └── ...
├── .env.example
├── .gitignore
├── package.json
├── pyproject.toml
└── README.md
```

## Task 1: Establish the Web and Windows Companion Foundations

**Files:**
- Create: `package.json`, `package-lock.json`, `tsconfig.json`, `next.config.ts`, `postcss.config.mjs`, `eslint.config.mjs`, `vitest.config.ts`, `playwright.config.ts`
- Create: `src/app/api/health/route.ts`
- Create: `companion/pyproject.toml`, `companion/jarvis_companion/main.py`, `companion/jarvis_companion/api.py`
- Create: `companion/tests/test_health.py`
- Create: `.gitignore`, `.env.example`, `README.md`

**Interfaces:**
- Web health endpoint: `GET /api/health -> { status: "ok", app: "midcrush-jarvis-5.0" }`.
- Companion health endpoint: `GET /v1/health -> { status: "ok", companion: "midcrush-jarvis-companion" }`.
- Commands: `npm run dev`, `npm run test`, `npm run build`; in `companion/`, `python -m pytest` and `uvicorn jarvis_companion.main:app`.

- [ ] **Step 1: Write the failing web health test** in `tests/unit/health-route.test.ts`. Assert that GET returns HTTP 200 and the exact health payload above.
- [ ] **Step 2: Run the test to verify RED.** Run `npm test -- tests/unit/health-route.test.ts`. Expected: FAIL because the route does not yet exist.
- [ ] **Step 3: Create the minimal Next.js application and health route.** Use the current stable Next.js release, TypeScript, and App Router. Add the smallest configuration needed for Vitest and production builds.
- [ ] **Step 4: Write the failing companion health test** in `companion/tests/test_health.py`. Assert GET `/v1/health` returns the exact companion health payload.
- [ ] **Step 5: Run the companion test to verify RED.** Run `python -m pytest companion/tests/test_health.py -q`. Expected: FAIL because the endpoint is not defined.
- [ ] **Step 6: Implement the minimal FastAPI health endpoint** and a loopback-only launch command. Keep the companion separate from the Next.js process.
- [ ] **Step 7: Run both test suites and the web build.** Run `npm test`, `npm run build`, and `python -m pytest companion/tests -q`. Expected: all pass.
- [ ] **Step 8: Commit the foundation** with message `chore: establish JARVIS web and companion foundations`.

## Task 2: Build the Reference-Inspired Dashboard Shell

**Files:**
- Create: `src/app/(dashboard)/layout.tsx`, `src/app/(dashboard)/page.tsx`
- Create: `src/app/(dashboard)/agents/page.tsx`, `workflows/page.tsx`, `connections/page.tsx`, `tasks/page.tsx`, `history/page.tsx`, `settings/page.tsx`
- Create: `src/components/shell/AppShell.tsx`, `Sidebar.tsx`, `TopBar.tsx`
- Create: `src/components/orb/JarvisOrb.tsx`, `OrbState.ts`
- Create: `src/components/dashboard/OverviewPanel.tsx`, `ActivityPanel.tsx`, `AgentStatusPanel.tsx`
- Create: `src/app/globals.css`
- Test: `src/components/shell/AppShell.test.tsx`, `src/components/orb/JarvisOrb.test.tsx`

**Interfaces:**
- Navigation destinations: Overview, Agents, Workflows, Connections, Tasks, History, Settings.
- Orb states: `idle | listening | thinking | speaking | error`; visual state must be driven by a typed prop, not hidden internal assumptions.
- Overview includes assistant status, agent status, task summaries, recent activity, and the central orb.
- Agents, Workflows, Connections, Tasks, History, and Settings routes must be real navigable pages, even where a later milestone supplies the full working feature.

- [ ] **Step 1: Write the failing shell tests.** Assert all seven navigation labels are rendered and that the Overview page includes the JARVIS orb and task/activity panels.
- [ ] **Step 2: Run focused tests to verify RED.** Run `npm test -- src/components/shell/AppShell.test.tsx src/components/orb/JarvisOrb.test.tsx`. Expected: FAIL because the components are absent.
- [ ] **Step 3: Implement the shell and route structure.** Use a dark, polished, cinematic dashboard with a collapsible sidebar, responsive panels, restrained violet/cyan highlights, and a light theme option. Use original CSS/SVG/CSS-gradient visual effects for the orb.
- [ ] **Step 4: Implement the orb state visualizer.** Provide distinct idle, listening, thinking, speaking, and error states. Respect reduced-motion settings and avoid a permanently busy animation when idle.
- [ ] **Step 5: Verify the tests and run a browser smoke test.** Run `npm test`, `npm run build`, then `npm run test:e2e -- --grep "dashboard navigation"`. Expected: all seven destinations load and the layout remains usable at desktop and narrow widths.
- [ ] **Step 6: Commit** with message `feat: add the JARVIS reference-inspired dashboard shell`.

## Task 3: Add Gemini Text Reasoning and a Safe Tool Contract

**Files:**
- Create: `src/lib/gemini/server-client.ts`, `models.ts`, `errors.ts`
- Create: `src/lib/contracts/chat.ts`, `src/lib/actions/registry.ts`, `policy.ts`
- Create: `src/app/api/chat/route.ts`
- Create: `src/features/chat/ChatPanel.tsx`, `useChat.ts`
- Test: `src/lib/contracts/chat.test.ts`, `src/app/api/chat/route.test.ts`, `src/lib/actions/policy.test.ts`

**Interfaces:**
- Request: `{ message: string, previousInteractionId?: string }`.
- Response: `{ text: string, interactionId?: string }`.
- `getGeminiServerClient(): GoogleGenAI` reads `GEMINI_API_KEY` only in server-only code and pins the required API version for the chosen API.
- `classifyActionRisk(actionName: string): "read" | "low" | "sensitive" | "unknown"`.
- `isActionAllowed(actionName: string, approved: boolean): boolean`; unknown actions are always rejected, sensitive actions require explicit approval.
- Use the Gemini Interactions API for text turns through the official `@google/genai` SDK. Read current model configuration from `GEMINI_TEXT_MODEL`.

- [ ] **Step 1: Write schema tests** for a valid short message, an empty message, an over-limit message, malformed interaction ID, and unknown request fields.
- [ ] **Step 2: Run tests to verify RED.** Run `npm test -- src/lib/contracts/chat.test.ts`. Expected: FAIL because the schema is missing.
- [ ] **Step 3: Implement Zod schemas** with a bounded message size and typed error responses.
- [ ] **Step 4: Write failing action-policy tests.** Assert safe read actions can proceed, an unapproved sensitive action cannot proceed, and an unknown action is rejected even when the model requests it.
- [ ] **Step 5: Run policy tests to verify RED.** Run `npm test -- src/lib/actions/policy.test.ts`. Expected: FAIL because the policy module is missing.
- [ ] **Step 6: Implement the action registry and policy.** Only actions registered in application code can be offered to Gemini; model output is a request, not authority to execute.
- [ ] **Step 7: Write route tests** for missing API key (safe 503), invalid request (400), provider failure (502 with sanitized message), and a successful Gemini interaction. Inject a test client at the server boundary; assert the permanent key is never present in the response.
- [ ] **Step 8: Run route tests to verify RED, then implement the server-only Gemini client and `POST /api/chat`.** Ensure secrets are not included in browser props or logging.
- [ ] **Step 9: Connect the ChatPanel** to the route with loading, cancel/error, and conversation-history states.
- [ ] **Step 10: Run the full web test suite and production build.** Run `npm test` and `npm run build`. Expected: all pass.
- [ ] **Step 11: Commit** with message `feat: connect Gemini text reasoning`.

## Task 4: Add Gemini Live Voice Through WebRTC

**Files:**
- Create: `src/app/api/live/session/route.ts`
- Create: `src/lib/gemini/live-session.ts`, `src/features/voice/live-events.ts`
- Create: `src/features/voice/useGeminiLive.ts`, `VoiceControls.tsx`
- Modify: `src/components/orb/JarvisOrb.tsx`, `src/app/(dashboard)/page.tsx`
- Test: `src/app/api/live/session/route.test.ts`, `src/features/voice/live-events.test.ts`, `src/features/voice/useGeminiLive.test.ts`

**Interfaces:**
- `POST /api/live/session -> { interactionId: string, authToken: string, model: string }`; return only the interaction-scoped token, never `GEMINI_API_KEY`.
- Server creates an interaction with `model: GEMINI_LIVE_MODEL ?? "gemini-live-1"`, `store: false`, and a concise system instruction, then creates the interaction-scoped auth token.
- Browser connects with `InteractionWebRTCTransport` from `@google/genai`, streams microphone audio, and receives Gemini audio and transcript/status events.
- UI state maps to `idle | requesting_permission | connecting | listening | thinking | speaking | disconnected | error`.

- [ ] **Step 1: Write tests for the Live session route.** Assert it creates a Live interaction using `store: false`, mints an interaction-scoped token, returns only the interaction ID/token/model, and rejects an absent API key.
- [ ] **Step 2: Run tests to verify RED.** Run `npm test -- src/app/api/live/session/route.test.ts`. Expected: FAIL because the route is missing.
- [ ] **Step 3: Implement the server Live-session creator** with the official SDK pinned to `v1beta`. Keep the API key in server-only code and sanitize provider errors.
- [ ] **Step 4: Write event-state tests** for connected, user transcript, assistant transcript, speaking/audio output, interrupted turn, expired token, network error, and clean disconnect.
- [ ] **Step 5: Run event tests to verify RED, then implement the state reducer** that maps Google Live events to the UI state machine.
- [ ] **Step 6: Write hook lifecycle tests** ensuring microphone permission denial shows a recoverable error and stop/unmount releases every MediaStream track and closes the session.
- [ ] **Step 7: Run hook tests to verify RED, then implement `useGeminiLive`.** Use browser WebRTC with the SDK's `InteractionWebRTCTransport`; do not expose the permanent key.
- [ ] **Step 8: Connect voice controls to the orb.** The orb should animate according to actual microphone/session/model events, not just a timer. Display live transcript captions and a clear microphone mute/stop control.
- [ ] **Step 9: Run all web tests and build.** Run `npm test` and `npm run build`. Then run the manual live checklist: permission allowed/denied, first response audio, user interruption, mute, stop, refresh, and network loss.
- [ ] **Step 10: Commit** with message `feat: add Gemini Live voice conversations`.

## Task 5: Build a Secure Windows Companion with Allowlisted Desktop Actions

**Files:**
- Create: `companion/jarvis_companion/security.py`, `schemas.py`, `app_catalog.py`, `desktop.py`, `api.py`
- Create: `companion/tests/test_security.py`, `test_schemas.py`, `test_app_catalog.py`, `test_desktop.py`, `test_api.py`
- Modify: `companion/pyproject.toml`

**Interfaces:**
- Service binds to `127.0.0.1` only; default port `8765`.
- `GET /v1/health -> { status: "ok", companion: "midcrush-jarvis-companion" }`.
- `GET /v1/apps -> { apps: Array<{ id: string, name: string, running: boolean }> }`.
- `POST /v1/apps/open` accepts only `{ appId: "notepad" | "calculator" | "browser" }` for the first iteration and returns `{ appId: string, status: "started" | "already_running" }`.
- `require_companion_token(token: str | None) -> None` validates an unpredictable per-install pairing token using constant-time comparison.
- `open_allowlisted_app(app_id: AppId) -> OpenAppResult` resolves a fixed application entry and starts it without `shell=True` or model-supplied executable paths.
- Use pywinauto UIA backend for read-only discovery of supported running windows; do not automate password fields or private account screens in the first iteration.

- [ ] **Step 1: Write security and schema tests.** Cover missing token, wrong token, valid token, invalid origin, wrong content type, unknown app ID, path-like app ID, and shell metacharacters.
- [ ] **Step 2: Run tests to verify RED.** Run `python -m pytest companion/tests/test_security.py companion/tests/test_schemas.py -q`. Expected: FAIL because the validators and models are missing.
- [ ] **Step 3: Implement token validation and strict Pydantic request schemas.** Enforce loopback host, explicit browser origin allowlist, custom auth header, JSON content type, bounded payloads, and disabled wildcard CORS.
- [ ] **Step 4: Write app catalog tests** asserting each supported ID maps to a fixed Windows application target and arbitrary commands/paths are not accepted.
- [ ] **Step 5: Run catalog tests to verify RED, then implement the fixed app catalog.**
- [ ] **Step 6: Write desktop adapter tests** asserting supported app IDs can be launched and unsupported IDs are rejected before the platform launcher is called.
- [ ] **Step 7: Run desktop tests to verify RED, then implement the Windows adapter** using fixed executable/URI mappings and `subprocess.Popen(..., shell=False)`. Add pywinauto UIA for supported window discovery and wait with bounded timeouts.
- [ ] **Step 8: Add a first-run pairing secret.** Generate a high-entropy per-install credential, store it through Windows Credential Manager/keyring, and show a one-time local pairing code for the user to enter into dashboard Settings. Never log the credential.
- [ ] **Step 9: Implement authenticated FastAPI routes** and ensure the service starts on loopback only. Add a Windows-only integration test for the real UIA backend; mark it skipped on non-Windows CI.
- [ ] **Step 10: Run companion tests.** Run `python -m pytest companion/tests -q` on a Windows machine, plus platform-independent tests in CI. Expected: all applicable tests pass.
- [ ] **Step 11: Commit** with message `feat: add secure Windows desktop companion`.

## Task 6: Pair the Dashboard, Show Tasks, and Gate Sensitive Actions

**Files:**
- Create: `src/app/api/companion/health/route.ts`, `src/features/companion/CompanionSettings.tsx`, `src/features/companion/companion-client.ts`
- Create: `src/features/tasks/TaskCenter.tsx`, `src/features/tasks/task-store.ts`
- Create: `src/features/actions/ApprovalDialog.tsx`, `src/features/actions/approval-store.ts`
- Modify: `src/app/(dashboard)/settings/page.tsx`, `src/app/(dashboard)/tasks/page.tsx`, `src/components/dashboard/OverviewPanel.tsx`
- Test: `src/features/companion/companion-client.test.ts`, `src/features/tasks/task-store.test.ts`, `src/features/actions/approval-store.test.ts`, `tests/e2e/jarvis-first-run.spec.ts`

**Interfaces:**
- Companion view state: `unpaired | connecting | connected | disconnected | error`.
- Task status: `queued | running | awaiting_approval | completed | failed | cancelled`.
- Each task record contains `id`, `title`, `status`, `createdAt`, `updatedAt`, and step/event history.
- Approval request contains `actionId`, `description`, `risk`, and explicit `approve`/ `reject` callbacks. Unknown and sensitive actions default to blocked until approval.

- [ ] **Step 1: Write companion-client tests** for health success, connection refused, missing pairing, and invalid token.
- [ ] **Step 2: Run tests to verify RED, then implement pairing and connection-status UI.** Pairing code remains in component memory and is not persisted in localStorage.
- [ ] **Step 3: Write task-store tests** for all six statuses, progress events, cancellation, and stable ordering.
- [ ] **Step 4: Run tests to verify RED, then implement the task center and overview summary.** Use local browser persistence for the first milestone; keep data format versioned for later migration.
- [ ] **Step 5: Write approval-store tests** for approve, reject, dismiss, duplicate approval, timeout, and unknown tool refusal.
- [ ] **Step 6: Run tests to verify RED, then implement the approval dialog and action gate.** The UI must show what action will happen and where before accepting approval.
- [ ] **Step 7: Connect the first allowlisted desktop app action** to Gemini tool selection through the shared action registry. The server validates the action, and the companion independently validates the action ID. Opening an app is available as a low-risk action; all sensitive/external actions remain blocked until a future connector-specific approval implementation exists.
- [ ] **Step 8: Write and run the Playwright first-run flow.** Verify dashboard load, companion unpaired/paired states, open an allowlisted app after user request, task status update, reject an unapproved sensitive action, and confirm stop/disconnect states.
- [ ] **Step 9: Run full web tests, e2e tests, companion tests, and production build.** Run `npm test`, `npm run test:e2e`, `npm run build`, and `python -m pytest companion/tests -q`. Record any Windows-only checks that cannot run in Linux CI separately.
- [ ] **Step 10: Commit** with message `feat: pair Windows companion and add task approval center`.

## Later Plans (Not Included in This First-Release Branch)

These are part of the approved product direction and must not be silently dropped. They need their own implementation plans after the first vertical slice is verified:

1. **Agents and activity graph:** named task-specialized Gemini agent roles, orchestration, agent status, trace/step timeline, and neural activity visualization. All roles continue to use Gemini.
2. **Workflow builder and engine:** visual node canvas, typed workflow definition, triggers, conditions, Gemini reasoning node, approval node, action nodes, saved workflows, execution state, pause/resume/cancel, and audit log.
3. **Connections hub and provider integrations:** provider-by-provider OAuth/API adapters for Google Workspace, Notion, and additional services from the reference. Every provider must have real auth, least-privilege scopes, health status, disconnect, and tests before being called available.
4. **Persistent data and sync:** migrate first-release local task/history state to a versioned SQLite data layer with export/clear controls and a documented backup path.
5. **Packaging and startup:** signed Windows installer, automatic start option explicitly controlled by the user, tray status, updater, and clean uninstall.

## References

- Gemini Live Interactions API: https://aistudio.google.com/docs/live-api/live-interactions
- Gemini Live SDK quickstart: https://aistudio.google.com/docs/live-api/get-started-sdk
- Gemini Interactions API overview: https://ai.google.dev/gemini-api/docs/interactions
- Google Gen AI JavaScript SDK: https://googleapis.github.io/js-genai/
- Next.js App Router: https://nextjs.org/docs/app
- FastAPI security and strict content-type guidance: https://fastapi.tiangolo.com/advanced/strict-content-type/
- pywinauto UI Automation: https://pywinauto.readthedocs.io/en/latest/

## Handoff

Plan is ready for review. The recommended execution mode is **Native**: implement task-by-task in this session, run fresh tests/builds after each task, and review the branch at the end. The web dashboard, server-side Gemini integration, WebRTC Live session, and Windows companion share typed contracts and should be coordinated in one implementation context. No product code or dependency installation should begin until the user approves this plan and confirms the execution mode.
