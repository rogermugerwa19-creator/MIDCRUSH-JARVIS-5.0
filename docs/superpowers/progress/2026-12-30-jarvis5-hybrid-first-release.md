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
- Task 1 completion is pending the next CI run on the implementation commit. Do not mark complete until both test jobs pass.
