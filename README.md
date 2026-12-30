# MIDCRUSH JARVIS 5.0

A Gemini-powered hybrid desktop assistant inspired by the JARVIS demonstration supplied for this project.

## Architecture

- Browser dashboard: Next.js and TypeScript.
- AI brain and real-time voice: Google Gemini API and Gemini Live Interactions.
- Windows companion: a separate local service for narrowly allowlisted desktop actions.
- Security: the permanent Gemini API key stays on the server; sensitive actions require explicit confirmation.

## Dashboard

The first dashboard shell includes Overview, Agents, Workflows, Connections, Tasks, History, and Settings. It includes a five-state JARVIS orb visualizer and dark/light themes. Integration statuses remain marked as pending until the real Gemini and companion services are connected.

## Gemini text chat

- Set `GEMINI_API_KEY` and `GEMINI_TEXT_MODEL` in your local `.env.local` file. Select a text model enabled for your API key.
- The chat API runs only on the server. The permanent key is never sent to browser code.
- Conversation continuation uses Gemini Interactions with `store: true` and a previous interaction ID. This means prompts are sent to Google and conversation state is retained by Google's Interactions service so JARVIS can continue the same conversation.
- Gemini can request one registered desktop app action: Notepad, Calculator, or the default browser. The server validates the model's function call and returns a pending proposal; the browser displays a confirmation card before contacting the companion.
- The browser calls the companion directly at `http://127.0.0.1:8765`; the hosted Next.js server never tries to reach the user's loopback device. The pairing token stays in the shared in-memory dashboard context, is sent only to the local companion as its auth header, and is never included in a Gemini prompt or Interactions request.\n- After the companion responds, the browser sends the result back as a Gemini function result so JARVIS can provide a grounded reply. Unknown tool calls, malformed app IDs, and multiple simultaneous desktop calls are blocked. Sensitive/external actions remain unavailable until connector-specific approval and integration work is implemented.

## Gemini Live voice

- The voice button starts the microphone only after the user presses **Start voice** and grants browser microphone permission.
- Live sessions use Gemini Live Interactions on `v1beta`, `store: false`, and WebRTC with a short-lived interaction token. The permanent `GEMINI_API_KEY` remains server-side.
- Google currently requires a paid-tier Gemini API key for `gemini-live-1`. A key without Live access will produce a visible setup/provider error instead of a fake connected state.
- Live voice can request the same single desktop action: Notepad, Calculator, or the default browser. The WebRTC client validates each `function_call`; a valid request appears as a confirmation card, and only after the user confirms does the browser contact the paired companion and send a `function_result` back over Live. Unsupported or malformed calls are rejected without running anything.
- Live audio is sent to Google for real-time processing. Live session state is temporary; the text-chat feature has separate stored-interaction behavior described above.

## Windows companion

The local companion listens only on `127.0.0.1:8765`.

Install and start it from the project folder:

```powershell
cd companion
python -m pip install -e ".[dev,windows]"
python -m jarvis_companion.main
```

- On first start, the companion creates a high-entropy pairing token and stores it in Windows Credential Manager through the `keyring` package. It prints the token once to the companion console; keep it private.
- On later starts, it reuses the stored token without printing it again.
- For non-Windows development, set `JARVIS_COMPANION_TOKEN` explicitly. The program will not silently create a changing in-memory token.
- Set `JARVIS_DASHBOARD_ORIGIN` to the exact dashboard origin, for example `http://localhost:3000`. Only that origin is allowed by CORS and the API checks.
- The first-release app catalog contains Notepad, Calculator, and the default browser (opened to `about:blank`). Unknown IDs, command strings, executable paths, and extra request fields are rejected.
- App discovery reads window titles through the Windows UI Automation backend. It does not focus windows or inspect private account screens.
- The API requires the pairing token for app discovery and launch requests. Launches use fixed targets and never invoke a shell.
- The dashboard keeps the pairing token only in shared in-memory state while navigating between pages. It is cleared on full refresh or explicit disconnect; it is never written to localStorage.
- The dashboard pairing form, in-memory pairing state, allowlisted app launcher, task timeline, and approval center are implemented. App launches requested through Gemini require a separate confirmation in the browser.

Run companion tests:

```powershell
cd companion
python -m pytest
```

## Development

The approved design and first-release implementation plan are in `docs/superpowers/`.

- `npm install`
- `npm run dev`
- `npm test`
- `npm run build`
- `npx playwright install chromium`
- `npm run test:e2e`

Copy `.env.example` to `.env.local`. Never commit secrets.
