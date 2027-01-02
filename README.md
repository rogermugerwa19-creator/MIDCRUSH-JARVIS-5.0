# MIDCRUSH-JARVIS 5.0

A local-first, autonomous **Windows desktop AI assistant** combining a cinematic multi-agent desktop UI (**Tauri v2 + React + TypeScript + `@xyflow/react` + Recharts**) with the complete, preserved **MIDCRUSH-JARVIS** Python engine (**native Windows OS control, Playwright browser automation, Gemini Live / local voice, DPAPI secret store, and 17 native plugins**).

## Architecture

```text
MIDCRUSH-JARVIS-5.0/
├── apps/desktop/          # Tauri v2 + React 18 + TypeScript + Vite frontend
│   ├── src/
│   │   ├── components/    # 3D ParticleOrb, Sidebar, OverviewModal, ApprovalBanner, ActivityDrawer
│   │   ├── views/         # Network, Dashboard, Talk, Workflows, Files, Connections, Assistant, Account
│   │   ├── hooks/         # Live AudioContext + voice session hook
│   │   ├── services/      # Typed REST + auto-reconnecting WebSocket client
│   │   └── styles/        # Hybrid Dark/Light dual-theme design system (Magenta, Cyan, Emerald)
│   └── src-tauri/         # Native Windows Tauri v2 shell managing the Python sidecar
├── engine/                # Complete preserved MIDCRUSH-JARVIS engine + 5.0 bridge
│   ├── actions/           # 28 preserved OS/window/browser/file/dev actions
│   ├── agents/            # 5 specialized agent profiles (Image, Copywriter, Research, Publisher, Assistant)
│   ├── bridge/            # FastAPI + WebSocket sidecar, SQLite store, 153+ app catalog, DAG workflow runner
│   ├── core/              # UIA screen_agent, app-scoped computer_use, tasks, routines, DPAPI secretstore
│   ├── plugins/           # 17 preserved native plugins (Google Workspace, GitHub, Jira, Supabase, WhatsApp...)
│   ├── providers/         # Multi-provider LLM/STT/TTS abstraction
│   └── run_bridge.py      # Launches local bridge on http://127.0.0.1:8765
├── scripts/               # One-command dev launchers (dev.ps1 / dev.sh)
├── tests/                 # Ported regression tests + new test_bridge_v5.py
└── tools/                 # Ported verification & audit tools
```

## Key Features

- **Overview Overlay & 5 Ready Agents**: Floating dark glass hub with the audio-reactive 3D Particle Orb and `Image agent`, `Copywriter`, `Research agent`, `Publisher`, and `Assistant agent`.
- **Interactive Neural Network Graph (`NETWORK`)**: Live radial hub graph (`• LIVE`, active link counts, pulsing tool spokes, unread badges, quick inspector, slide-over `Activity` drawer).
- **Visual Workflow Builder (`WORKFLOWS`)**: Drag-and-drop `@xyflow/react` dotted canvas with searchable node palette, starter templates, live node highlighting during runs, and **`Ask before publishing`** human-in-the-loop approval gates.
- **Unified 150+ App Connections Hub (`CONNECTIONS`)**: Combines preserved native plugins, a pluggable **MCP Server Manager**, and an optional **Composio / Pipedream / Nango** OAuth aggregator catalog (153 apps) with 30-second health/count polling.
- **Live Voice Call (`TALK`)**: Real-time microphone metering, animated waveform, Gemini Live / OpenAI Realtime / local Whisper+Piper selection, and optional `"Hey Jarvis"` wake word.
- **Native Windows Desktop Control**: Full window management by app name, UI Automation-first `screen_agent`, app-scoped `computer_use` permissions, Playwright browser control, and DPAPI secret encryption preserved from `MIDCRUSH-JARVIS`.
- **Hybrid Dual-Theme Design**: Obsidian dark AI core + crisp light productivity views (Workflows, Connections, Files), switchable between `Hybrid`, `Dark`, and `Light` with `Electric Magenta`, `Arc Cyan`, and `Emerald Pulse` accents.

## Quick Start (Windows 11)

```powershell
# 1. Install Python engine + bridge dependencies
pip install -r engine/requirements.txt -r engine/requirements-bridge.txt

# 2. Install desktop UI dependencies
cd apps/desktop
npm install
cd ../..

# 3. Launch both the engine bridge and desktop UI
.\scripts\dev.ps1
```

To build the native Windows desktop installer (requires Rust & Microsoft Edge WebView2):

```powershell
cd apps/desktop
npx tauri build
```

## Testing

```bash
python3 -m unittest tests/test_bridge_v5.py -v
cd apps/desktop && npm run build
```

## Attribution & License

Engine components under `engine/` preserve the original work and attribution of `MIDCRUSH-JARVIS` (based on MARK LVIII by FatihMakes). See [LICENSE](LICENSE) for details.