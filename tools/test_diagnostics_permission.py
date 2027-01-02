"""Permission-boundary tests for read-only screen and browser diagnostics."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import diagnostics


class DiagnosticsPermissionTests(unittest.TestCase):
    def test_screen_diagnostics_waits_for_app_approval(self):
        with patch("core.computer_use._resolve_app",
                   return_value=("chrome", "Chrome", "chrome.exe")), \
             patch("core.computer_use.with_app_permission",
                   return_value="[CONFIRMATION_PENDING]") as gate, \
             patch.object(diagnostics, "_diagnostics_unchecked") as build:
            result = diagnostics.diagnostics({"mode": "screen"})

        self.assertIn("CONFIRMATION_PENDING", result)
        gate.assert_called_once()
        self.assertEqual(gate.call_args.kwargs["action"], "diagnose")
        self.assertEqual(gate.call_args.kwargs["target_app"], "chrome.exe")
        build.assert_not_called()


    def test_app_debug_waits_for_approved_application_access(self):
        with patch("core.computer_use._resolve_app",
                   return_value=("notepad", "Notepad", "notepad.exe")), \
             patch("core.computer_use.with_app_permission",
                   return_value="[CONFIRMATION_PENDING]") as gate, \
             patch.object(diagnostics, "_diagnostics_unchecked") as build:
            result = diagnostics.diagnostics({"mode": "app_debug", "target_app": "Notepad"})
        self.assertIn("CONFIRMATION_PENDING", result)
        gate.assert_called_once()
        self.assertEqual(gate.call_args.kwargs["action"], "diagnose")
        self.assertEqual(gate.call_args.kwargs["target_app"], "notepad.exe")
        build.assert_not_called()

    def test_runtime_only_diagnostics_do_not_request_desktop_access(self):
        with patch.object(diagnostics, "_diagnostics_unchecked",
                          return_value="runtime report") as build, \
             patch("core.computer_use.with_app_permission") as gate:
            result = diagnostics.diagnostics({"mode": "runtime"})
        self.assertEqual(result, "runtime report")
        gate.assert_not_called()
        build.assert_called_once()

    def test_explicit_browser_debug_command_does_not_wait_for_second_approval(self):
        with patch.object(diagnostics, "_diagnostics_unchecked",
                          return_value="read-only browser report") as build, \
             patch("core.computer_use.with_app_permission") as gate:
            result = diagnostics.diagnostics({"mode": "browser_debug"})
        self.assertEqual(result, "read-only browser report")
        gate.assert_not_called()
        self.assertEqual(build.call_args.kwargs["approved_app"], "")

    def test_browser_diagnostics_only_inspect_the_approved_browser(self):
        view = SimpleNamespace(
            app="chrome.exe", title="Google Chrome", source="uia",
            degraded=False, elements=[], reason="no readable controls",
        )
        with patch("core.screenview._OS", "windows"), \
             patch("core.screenview.front_windows", return_value=[
                 (101, "chrome.exe", "Google Chrome"),
                 (202, "firefox.exe", "Mozilla Firefox"),
             ]), \
             patch("core.screenview.look", return_value=view) as look:
            lines = diagnostics._browser_window_report(allowed_process="chrome.exe")

        self.assertEqual(look.call_count, 1)
        self.assertEqual(look.call_args.kwargs["target_pid"], 101)
        joined = "\n".join(lines)
        self.assertIn("Google Chrome", joined)
        self.assertNotIn("Mozilla Firefox", joined)


if __name__ == "__main__":
    unittest.main(verbosity=2)
