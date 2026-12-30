# MIDCRUSH JARVIS 5.0

A Gemini-powered hybrid desktop assistant inspired by the JARVIS demonstration supplied for this project.

## Architecture

- Browser dashboard: Next.js and TypeScript.
- AI brain and real-time voice: Google Gemini API and Gemini Live Interactions.
- Windows companion: a separate local service for narrowly allowlisted desktop actions.
- Security: the permanent Gemini API key stays on the server; sensitive actions require explicit confirmation.

## Development

The approved design and first-release implementation plan are in `docs/superpowers/`.

- `npm install`
- `npm run dev`
- `npm test`
- `npm run build`

Windows companion:

- `cd companion`
- `python -m pip install -e ".[dev,windows]"`
- `python -m pytest`

Copy `.env.example` to `.env.local` and add your own Gemini API key locally. Never commit secrets.
