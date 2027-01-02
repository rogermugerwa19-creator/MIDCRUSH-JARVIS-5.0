"""Unit tests for native, read-only Chromium DevTools diagnostics."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import browser_debugger


class BrowserDebuggerTests(unittest.TestCase):
    def test_safe_url_drops_query_and_fragment(self):
        self.assertEqual(
            browser_debugger._safe_url("https://example.com/path?token=secret#section"),
            "https://example.com/path",
        )

    def test_no_remote_debug_endpoint_reports_limitation_without_launching(self):
        with patch.object(browser_debugger, "_devtools_endpoints", return_value=[]):
            rows = browser_debugger.inspect_existing_browser()
        joined = "\n".join(rows)
        self.assertIn("NOT EXPOSED", joined)
        self.assertIn("did not relaunch the browser", joined)

    def test_only_existing_chromium_process_debug_ports_are_discovered(self):
        class FakeProcess:
            def __init__(self, name, cmdline):
                self.info = {"name": name, "cmdline": cmdline}

        fake_psutil = SimpleNamespace(
            process_iter=lambda _attrs: [
                FakeProcess("chrome.exe", ["chrome.exe", "--remote-debugging-port=9222"]),
                FakeProcess("notepad.exe", ["notepad.exe", "--remote-debugging-port=9223"]),
                FakeProcess("msedge.exe", ["msedge.exe", "--remote-debugging-port=0"]),
            ],
            NoSuchProcess=type("NoSuchProcess", (Exception,), {}),
            AccessDenied=type("AccessDenied", (Exception,), {}),
            ZombieProcess=type("ZombieProcess", (Exception,), {}),
        )
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            self.assertEqual(
                browser_debugger._devtools_endpoints(),
                ["http://127.0.0.1:9222"],
            )

    def test_endpoint_failure_does_not_touch_browser(self):
        with patch.object(browser_debugger, "_devtools_endpoints",
                          return_value=["http://127.0.0.1:9222"]), \
             patch.object(browser_debugger, "_probe", return_value=None):
            rows = browser_debugger.inspect_existing_browser()
        self.assertIn("did not answer /json/version", "\n".join(rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
