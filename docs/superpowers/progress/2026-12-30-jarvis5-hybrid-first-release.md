# SDD ledger — plan: docs/superpowers/plans/2026-12-30-jarvis5-hybrid-first-release.md

## Workspace and pre-flight

- Ruling: Use the approved remote feature branch `design/jarvis5-gemini-hybrid` as the isolated workspace. — Direct GitHub network access from the local container is unavailable, while the connected GitHub integration can create isolated branch commits and GitHub Actions can run the tests. — Cost if wrong: less convenient local debugging; mitigate by relying on full CI output and retaining all changes off `main`.
- Pre-flight: Task 1 creates the FastAPI app and health endpoint; Task 5 extends the same companion app with authentication, schemas, and allowlisted actions. Keep the app factory and API routes modular.
- Pre-flight: Task 1 creates a Next.js App Router health endpoint; Task 3 adds separate Gemini routes and should use a server-only Gemini client without coupling to the health endpoint.

## Task 1 — web and companion foundations

- RED: companion health test failed to import `jarvis_companion.main` because the module did not exist (GitHub Actions run 52830707274, companion job).
- RED: web health test failed to import `src/app/api/health/route` because the route did not exist (GitHub Actions run 52830707274, web job).
- GREEN implementation added: `companion/jarvis_companion/api.py` and `main.py` (loopback host 127.0.0.1, port 8765).
- GREEN implementation added: `src/app/api/health/route.ts`.
- Task 1 remains open until the production dashboard build and companion suite are verified with Task 2's final CI run.

## Task 2 — reference-inspired dashboard shell

- RED: after enabling TSX discovery, GitHub Actions run 52835504522 failed because `AppShell` and `JarvisOrb` were not implemented; the existing web health test still passed (1 pass, 4 component test files failed to load expected missing modules).
- Test discovery correction: Vitest's original `src/**/*.test.ts` pattern excluded the planned TSX component tests. The config now includes both `.test.ts` and `.test.tsx` files; the canonical new unit tests use `.test.ts` files.
- Implementation scope includes the required Next.js root layout, production browser-test configuration, and explicit pending states so preview pages do not imply unavailable Gemini services or app connectors are already working.
