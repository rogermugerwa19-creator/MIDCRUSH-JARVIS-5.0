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
- The first text-chat milestone does not execute app actions. Registered action names have a risk policy, but Gemini is not yet given desktop or external-action tools.

## Gemini Live voice

- The voice button starts the microphone only after the user presses **Start voice** and grants browser microphone permission.
- Live sessions use Gemini Live Interactions on `v1beta`, `store: false`, and WebRTC with a short-lived interaction token. The permanent `GEMINI_API_KEY` remains server-side.
- Google currently requires a paid-tier Gemini API key for `gemini-live-1`. A key without Live access will produce a visible setup/provider error instead of a fake connected state.
- Live audio is sent to Google for real-time processing. Live session state is temporary; the text-chat feature has separate stored-interaction behavior described above.

## Development

The approved design and first-release implementation plan are in `docs/superpowers/`.

- `npm install`
- `npm run dev`
- `npm test`
- `npm run build`
- `npx playwright install chromium`
- `npm run test:e2e`

Windows companion:

- `cd companion`
- `python -m pip install -e ".[dev,windows]"`
- `python -m pytest`

Copy `.env.example` to `.env.local`. Never commit secrets.
