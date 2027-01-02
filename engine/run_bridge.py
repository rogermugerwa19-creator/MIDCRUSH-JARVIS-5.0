"""Entrypoint to launch the MIDCRUSH-JARVIS 5.0 local engine bridge."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

import uvicorn  # noqa: E402


def main() -> None:
    host = os.environ.get("JARVIS_BRIDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("JARVIS_BRIDGE_PORT", "8765"))
    print(f"[JARVIS 5.0] Starting local engine bridge on http://{host}:{port}")
    uvicorn.run("bridge.server:app", host=host, port=port, reload=False, log_level="info")


if __name__ == "__main__":
    main()
