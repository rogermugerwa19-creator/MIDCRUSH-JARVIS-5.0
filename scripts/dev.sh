#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "[JARVIS 5.0] Starting local engine bridge on http://127.0.0.1:8765 ..."
python3 "$ROOT/engine/run_bridge.py" &
BRIDGE_PID=$!
trap 'kill "$BRIDGE_PID" 2>/dev/null || true' EXIT

echo "[JARVIS 5.0] Starting desktop frontend on http://localhost:5173 ..."
cd "$ROOT/apps/desktop"
npm run dev
