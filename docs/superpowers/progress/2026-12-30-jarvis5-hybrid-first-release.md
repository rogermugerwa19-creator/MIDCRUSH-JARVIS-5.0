# SDD ledger — plan: docs/superpowers/plans/2026-12-30-jarvis5-hybrid-first-release.md

## Workspace and pre-flight

- Ruling: Use the approved remote feature branch `design/jarvis5-gemini-hybrid` as the isolated workspace. — Direct GitHub network access from the local container is unavailable, while the connected GitHub integration can create isolated branch commits and GitHub Actions can run the tests. — Cost if wrong: less convenient local debugging; mitigate by relying on full CI output and retaining all changes off `main`.
- Pre-flight: Task 1 creates the FastAPI app and health endpoint; Task 5 extends the same companion app with authentication, schemas, and allowlisted actions. Keep the app factory and API routes modular.
- Pre-flight: Task 1 creates a Next.js App Router health endpoint; Task 3 adds separate Gemini routes and should use a server-only Gemini client without coupling to the health endpoint.

## Task 1 — web and companion foundations — DONE

- RED: companion health test failed to import `jarvis_companion.main` because the module did not exist (GitHub Actions run 52830707274, companion job).
- RED: web health test failed to import `src/app/api/health/route` because the route did not exist (GitHub Actions run 52830707274, web job).
- GREEN implementation added: `companion/jarvis_companion/api.py` and `main.py` (loopback host 127.0.0.1, port 8765).
- GREEN implementation added: `src/app/api/health/route.ts`.
- Verification: GitHub Actions run 52836832849 — web unit suite passed, production dashboard build passed, Chromium browser smoke tests passed, companion test passed, and `npm audit --audit-level=moderate` reported 0 vulnerabilities.

## Task 2 — reference-inspired dashboard shell — DONE

- RED: after enabling TSX discovery, GitHub Actions run 52835504522 failed because `AppShell` and `JarvisOrb` were not implemented; existing health test passed and the expected component imports were missing.
- Test discovery correction: Vitest's original `src/**/*.test.ts` pattern excluded the planned TSX component tests. The config now includes both `.test.ts` and `.test.tsx` files; the canonical new unit tests use `.test.ts` files.
- GREEN implementation: Next.js root layout; seven dashboard routes; responsive navigation; CSS animated JARVIS orb with five typed states; overview status, task, and activity panels; dark/light toggle; Playwright browser smoke tests.
- Verification: GitHub Actions run 52836470939 — 7 unit tests passed, Next production build passed, and 2 Chromium smoke tests passed, including all seven destinations, 390px narrow layout, and light-theme control.
- Security follow-up: Vitest was upgraded from 3.x to 5.1.2 and Node engine raised to >=22.12; CI now blocks on moderate-or-higher dependency advisories. GitHub Actions run 52836832849 completed all jobs successfully and reported 0 vulnerabilities.
- Ruling: keep the security audit gating CI rather than suppressing its result. The initial audit exposed a critical transitive `tinypool` advisory and moderate `@vitest/mocker` advisories. The approved version upgrade resolved the audit; do not use `npm audit fix --force` blindly.

## Task 3 — Gemini text reasoning and action-safety contract

- RED: GitHub Actions run 52837089272 — new schema, action-policy, and chat-handler test files failed to import their missing modules as expected; the existing 7 tests remained green.
- Implementation in progress: strict request schema, action-risk registry, dependency-injected chat handler, server-only Gemini client, and overview chat panel.
- Privacy ruling: text conversation continuation passes Gemini's previous interaction ID. The SDK requires stored interactions for this feature, so the route will set `store: true`; disclose that prompts and conversation state are processed and retained by Google's Interactions service. Gemini Live voice will use the separate live-session policy in Task 4.
