"""Self-troubleshooting for JERVIS itself.

Diagnosis is read-only. Screen inspection delegates to the existing app-scoped
permission gate. Source repair is an explicit, separately confirmed operation
and reuses the coding agent's backup, validation and undo safeguards.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from core import outcome

ROOT = Path(__file__).resolve().parent.parent
_TEST_MODULES = (
    "tools.test_computer_use",
    "tools.test_screen_agent",
    "tools.test_computer_control_screenact",
    "tests.test_chrome_foreground_matching",
    "tests.test_foreground_browser_detection",
    "tests.test_desktop_diagnostics",
    "tools.test_browser_debugger",
    "tools.test_diagnostics",
    "tools.test_native_browser_recovery",
)
_TEST_TIMEOUT_SECONDS = 150


def _diagnose() -> str:
    """Run a bounded, non-destructive regression check on JERVIS desktop control."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["QT_QPA_PLATFORM"] = "offscreen"
    command = [sys.executable, "-m", "unittest", *_TEST_MODULES]
    try:
        result = subprocess.run(
            command, cwd=str(ROOT), env=env, capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            timeout=_TEST_TIMEOUT_SECONDS, check=False,
        )
    except subprocess.TimeoutExpired:
        return outcome.unverified(
            "self_diagnosis",
            f"the desktop-control regression checks exceeded "
            f"{_TEST_TIMEOUT_SECONDS} seconds; no files were changed",
            scope="JERVIS desktop control",
        )
    except OSError as exc:
        return outcome.failed(
            "self_diagnosis",
            f"could not start the local test runner: {type(exc).__name__}: {exc}",
            executable=sys.executable,
        )

    output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
    tail = output[-4200:] if output else "(the test runner produced no output)"
    if result.returncode == 0:
        return (
            "JERVIS SELF-DIAGNOSIS: PASS\n"
            f"Python: {sys.version.split()[0]}\n"
            f"Project: {ROOT}\n"
            f"Checks: {', '.join(_TEST_MODULES)}\n"
            f"Result: all selected desktop-control regression tests passed.\n"
            f"{tail}"
        )
    return (
        "JERVIS SELF-DIAGNOSIS: FAIL\n"
        f"Python: {sys.version.split()[0]}\n"
        f"Project: {ROOT}\n"
        f"Failed check scope: desktop-control regression tests\n"
        "No source files, settings, credentials, or user data were changed.\n"
        "Failure output (latest portion):\n" + tail
    )


def self_repair(parameters: dict | None = None, response=None,
                player=None, session_memory=None) -> str:
    params = parameters or {}
    mode = str(params.get("mode") or "diagnose").strip().lower()

    if mode == "diagnose":
        return _diagnose()

    if mode == "screen":
        # Keep the existing app-specific permission boundary. This tool never
        # reads another app's screen merely because a user asked for a health check.
        from actions.diagnostics import diagnostics
        target_app = str(params.get("target_app") or "").strip()
        return diagnostics(
            {"mode": "screen", "target_app": target_app},
            response=response, player=player, session_memory=session_memory,
        )

    if mode == "repair":
        if params.get("confirm_repair") is not True:
            return outcome.ask(
                "self_repair",
                "May I let the coding agent inspect and repair JERVIS source code? "
                "It will back up changed files, run checks, and keep an undo path.",
            )
        instruction = (
            "Troubleshoot and repair only proven defects in this JERVIS repository. "
            "Start with the user's reported issue and the available regression-test "
            "failures. Preserve the current screen-observation/task-continuity design. "
            "Do not rewrite the project wholesale. Do not edit credentials, API keys, "
            "local configuration, memory, routines, user data, .git, or .venv. "
            "Do not install packages, elevate privileges, disable security controls, "
            "or make network/desktop actions during tests. Make the smallest targeted "
            "source changes, keep backups, run relevant regression tests, and report "
            "anything that cannot be verified on this machine."
        )
        from actions import dev_agent
        return dev_agent._start_improve(
            str(ROOT), instruction, speak=None, player=player,
        )

    return outcome.failed(
        "self_repair",
        "mode must be diagnose, screen or repair",
        mode=mode,
    )


TOOL = {
    "name": "self_repair",
    "description": (
        "JERVIS self-troubleshooting. Use mode='diagnose' to run a bounded, "
        "read-only set of desktop-control regression tests and report exact failures. "
        "Use mode='screen' to inspect the approved foreground app through the existing "
        "screen-diagnostics permission gate. Use mode='repair' only AFTER explaining "
        "the findings and obtaining the user's explicit approval; set confirm_repair=true. "
        "Repair delegates to the existing coding agent, which backs up changed source, "
        "validates changes, runs tests and provides undo. Never claim a physical mouse, "
        "microphone, browser or hardware issue is fixed based only on code tests."
    ),
    "brief": "JERVIS self-diagnosis and permission-gated, undoable source repair.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "mode": {
                "type": "STRING",
                "description": "diagnose | screen | repair (default diagnose)",
            },
            "target_app": {
                "type": "STRING",
                "description": "For screen mode, the app whose screen may be inspected after approval.",
            },
            "confirm_repair": {
                "type": "BOOLEAN",
                "description": "Must be true only after the user explicitly approves source repair.",
            },
        },
        "required": [],
    },
    "handler": self_repair,
}
