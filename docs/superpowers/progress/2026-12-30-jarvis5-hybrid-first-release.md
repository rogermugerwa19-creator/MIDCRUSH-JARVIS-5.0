# SDD ledger — plan: docs/superpowers/plans/2026-12-30-jarvis5-hybrid-first-release.md

## Workspace and pre-flight

- Ruling: Use the approved remote feature branch `design/jarvis5-gemini-hybrid` as the isolated workspace. — Direct GitHub network access from the local container is unavailable, while the connected GitHub integration can create isolated branch commits and GitHub Actions can run the tests. — Cost if wrong: less convenient local debugging; mitigate by relying on full CI output and retaining all changes off `main`.
- Pre-flight: Task 1 creates the FastAPI app and health endpoint; Task 5 extends the same companion app with authentication, schemas, and allowlisted actions. Keep the app factory and API routes modular.
- Pre-flight: Task 1 creates a Next.js App Router health endpoint; Task 3 adds separate Gemini routes and should use a server-only Gemini client without coupling to the health endpoint.

## Task 1 — web and companion foundations — DONE

- RED: companion and web health imports failed before their modules existed.
- GREEN: FastAPI companion health and Next.js API health endpoints added.
- Verification: GitHub Actions run 52836832849 — web unit suite, production build, browser tests, companion test passed; npm audit reported 0 vulnerabilities.

## Task 2 — reference-inspired dashboard shell — DONE

- RED: component tests failed before AppShell and JarvisOrb existed.
- GREEN: Next.js root layout; seven dashboard destinations; responsive navigation; animated orb with five typed states; overview status/task/activity panels; theme toggle; Playwright tests.
- Verification: GitHub Actions run 52836470939 — 7 unit tests, production build, 2 Chromium tests, companion health and audit passed.
- Security ruling: keep moderate-level npm audit blocking CI. Upgraded Vitest to 5.1.2 and Node to >=22.12 after audit found a critical transitive worker advisory; the patched tree has 0 vulnerabilities.

## Task 3 — Gemini text reasoning and action-safety contract — DONE

- RED: GitHub Actions run 52837089272 failed on the expected missing schema, policy and handler modules.
- GREEN: strict Zod request schema, action-risk registry, server-only Gemini client, sanitized dependency-injected chat handler, Interactions API route, and overview text chat panel.
- Privacy ruling: text-chat interactions use `store: true` and pass previous interaction IDs for continuity. UI and README disclose that the text chat is processed by Google's service and conversation state is retained for continuity.
- Ruling: Google Interactions calls are pinned to `v1beta`; Vitest alias resolution is configured explicitly.
- Verification: GitHub Actions run 52840307664 — 21 unit tests passed; production build passed; both Chromium checks passed; companion test passed; npm audit reported 0 vulnerabilities.

## Task 4 — Gemini Live voice through WebRTC — IN PROGRESS

- Verification limitation: GitHub Actions run 52840814492 remained queued during the Dec 30 Actions run-start incident; the official status feed listed Actions as degraded. The container's npm registry request also timed out, so the new tests' RED run has not yet been observed. The test imports' four production module paths were confirmed absent (GitHub contents API 404). Ruling: proceed with implementation from the committed tests while preserving run 52840814492 as the required later CI gate; do not declare the voice milestone done until CI is green.


- Provider/API ruling: use the Live Interactions API on `v1beta`, not the legacy `BidiGenerateContent` path. Create sessions with `store: false`, omit initial input, mint an interaction-scoped token on the server, then connect in the browser using `InteractionWebRTCTransport`.
- Provider requirement: Google currently documents `gemini-live-1` as a paid-tier model. The UI must report a provider/quota/access error honestly if the configured Gemini key lacks Live access.
- Reconnection rule: on `interaction.requires_reconnection`, detach the old WebRTC transport and reconnect the same interaction with the same token and live microphone stream; do not stop microphone tracks until the user stops or a reconnect fails.
- Error cleanup rule: fatal Live `error` and `interaction.status_update: failed` events cancel the failed session and release microphone tracks before the UI offers reconnect; transport exceptions also attempt cancellation before cleanup.
- Browser coverage: CI runs the entire Playwright suite, including an explicit-start voice test with a stubbed microphone stream and a controlled provider-configuration error.
- Privacy ruling: never return `GEMINI_API_KEY` to the browser. Only the short-lived interaction token, interaction ID, and configured model may cross the route boundary.
- RED tests are being added for the live-session endpoint, event-to-orb state mapping, microphone permission failure, mute, stop, and microphone track cleanup.

## Task 5 — secure Windows companion — IN PROGRESS

- RED: security/schema tests first failed because `security.py` and `schemas.py` did not exist; app-catalog and desktop tests first failed because their modules did not exist; API tests first failed because `api.py` did not expose the authenticated routes.
- GREEN: added constant-time pairing-token checks, exact-origin validation, loopback Host validation, JSON content-type validation, strict Pydantic app-ID schema, static Notepad/Calculator/default-browser catalog, and a launcher that uses fixed command arrays with `shell=False`.
- Added authenticated `GET /v1/apps` and `POST /v1/apps/open`, strict request size/type validation, no wildcard CORS, and loopback-only Host middleware.
- Added Windows UIA window-title discovery using read-only `Desktop(backend="uia").windows()` and `window_text()`; no focus/click/keyboard actions are present.
- Added per-install pairing token storage: explicit `JARVIS_COMPANION_TOKEN` for development, Windows Credential Manager via the optional `keyring` extra on Windows, generated 32-byte URL-safe secret on first run, and console display only when first created.
- Local verification: `python -m pytest -q` in the isolated companion test workspace — **72 passed**; `python -m compileall -q jarvis_companion tests` passed.
- Platform limitation: the actual Windows UIA discovery and Credential Manager integration still need verification on a real Windows machine with the `[windows]` extra installed.
- GitHub verification: the latest feature-branch CI run (#39, `52844693082`) is still queued due the Actions runner-start incident. Keep this task open until that run completes successfully and the Windows-specific behavior is separately checked on the user's Windows PC.

## Task 6 — dashboard, companion pairing, task history, and approvals — IN PROGRESS

- RED tests committed for companion connection states, loopback-only URL validation, allowlisted open-app requests, task lifecycle/persistence, and sensitive-action approvals.
- GREEN modules added: typed local companion client using only `127.0.0.1`, in-memory pairing token handling, authenticated app listing and launch, versioned task history, task/approval providers, approval lifecycle store, and a dialog that blocks unknown tools without an override path.
- UI wired: Settings has the Windows pairing form and allowlisted app launch controls; launching an app records a task; Tasks lists progress and exposes the approval center; Overview uses shared task, activity, and approval summaries.
- Browser flow added: mock the local companion API, pair with a test token, open Notepad by app ID, verify the task completion record, disconnect, verify the token clears, and confirm the task is visible on the Tasks page.
- Security note: the pairing token is held only in React component memory and is not written to browser storage. The companion client refuses non-loopback URLs.
- Verification pending: latest GitHub Actions run #53 is queued while runner assignment is delayed. Keep Task 6 open until unit tests, production build, full Playwright suite, companion tests, and audit pass. A real Windows pairing/launch check remains necessary for Task 5 platform-specific behavior.

- Session refinement: the pairing token is held in the root React provider, so it survives in-app navigation but is cleared by a full page refresh or explicit disconnect. The browser test checks that the token is absent from localStorage.
- Overview refinement: companion connection state is shown in the live module list; recent task events are displayed in Activity; task queue and approval center share the same provider as Settings and Tasks.
- Companion first-run browser test: mock the local API with the exact Playwright origin, pair, open Notepad, navigate across pages, reload to verify token clearing, disconnect, and check the saved task history.
- Additional guard: companion app launch remains disabled until the task store has hydrated from local browser storage.
- Current gate: wait for a successful CI run of the latest feature branch commit. Do not mark Tasks 4, 5, or 6 done on the basis of local tests alone. A real Windows desktop check remains pending.


## Task 6 — Gemini-to-Windows tool handoff

- Tests committed first: request-schema tests cover a registered function result, reject unregistered function names and extra fields, and reject mixed message/result requests; route tests cover pending action responses and stored-interaction continuation; desktop-action tests reject unknown tools, bad IDs, arbitrary fields, and multi-action batches; Playwright verifies no app opens before the user confirms.
- Architecture ruling: the Next.js server must not call `127.0.0.1` for the user's desktop. It only creates/continues Gemini Interactions and returns a strictly typed pending proposal. The browser calls the local loopback companion directly after the user confirms, then posts a constrained function result back to the same Gemini interaction. Cost if wrong: a remote deployment would launch an app on the server or leak local pairing state. Mitigation: local fetch stays in browser code; the token remains in the existing in-memory `TaskProvider` context and is not included in any Gemini/API chat payload.
- Action scope: one action per request, `open_supported_app` only, with fixed IDs `notepad`, `calculator`, and `browser`. A batch, unknown function, malformed arguments, or unsupported app ID is blocked; the companion independently checks the same allowlist and token.
- Verification limitation ruling: GitHub Actions has been queuing feature-branch runs since the Dec 30, 2026 runner-start degradation; the official status page currently reports Actions degraded and run-start delays. The local container has no checked-out repo and no npm package cache, so the new RED tests cannot be run locally as a substitute. Cost if wrong: type/test failures could remain undetected. Mitigation: keep all test/build/e2e/companion/audit checks mandatory in CI, do not mark this milestone done, and verify the current branch head after GitHub runner assignment recovers.
- Implementation status: strict chat request union, typed pending desktop-action schema, server-side tool classification, browser confirmation card, direct local companion call, result continuation, and task status/event updates are now in the implementation commit. **Task 6 remains IN PROGRESS until a fresh CI run is green.**


### Voice-triggered desktop actions — implementation added, verification pending

- The Live session creator now offers only `open_supported_app` with fixed IDs `notepad`, `calculator`, and `browser`; the Live interaction remains `store: false` and uses its short-lived interaction-scoped browser token.
- The WebRTC receive loop recognizes `function_call`, validates the call ID/name/arguments against the shared pending-action schema, and exposes a valid call to the voice UI without executing it. Unknown or malformed calls and a second call while one is pending are returned as errors using `function_result`.
- The voice panel shows a confirmation card. After the user's click it calls the loopback companion directly, records a task result, and replies with `function_result` over the same Live connection. Decline also returns a cancellation result without launching an app.
- Tests were added first for Live event parsing, supported/unsupported function calls, no execution before confirmation, function-result delivery, and Live session tool registration.
- **Verification still pending:** the latest implementation commit `72a6bf01283df08e1e82bc4fb72097b7dace36f6` has GitHub Actions run `52849275622` queued. Do not mark this voice-action slice or Task 6 done until the current branch's unit tests, production build, full Playwright suite, companion tests, and dependency audit pass.


## Phase Two — Task 7: Live Agents control room — IMPLEMENTED, VERIFICATION PENDING

- Added a pure agent-state model for four real modules: Gemini reasoning, Gemini Live voice, Windows companion, and task orchestrator.
- Gemini statuses derive only from server-side environment configuration booleans; the page never receives or renders secret values and does not label a configured service as a live session.
- Windows companion status comes from the shared paired-device state; task/approval status comes from the current task and approval stores.
- Replaced the Agents placeholder with a reference-inspired module dashboard, responsive topology graph, task/approval metrics, and recent real task activity. The graph is explicitly a state map and does not invent telemetry.
- Added unit tests for missing/configured Gemini settings, all companion states, active tasks, and pending approvals; added a Playwright test for the module cards, truthful setup statuses, graph, and mobile width.
- Browser test selectors were aligned to the actual heading and duplicate module labels.
- **Verification pending:** the new Agent screen, its tests, full production build, full Playwright suite, companion tests, and npm audit must all pass on the exact current branch head before this phase task is marked done.
