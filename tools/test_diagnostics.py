"""Read-only diagnostics regression tests for native browser and desktop debugging."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import diagnostics


class DiagnosticsTests(unittest.TestCase):
    def test_browser_report_flags_visible_network_error(self):
        view = SimpleNamespace(
            app="chrome.exe", title="Google Chrome", pid=1234, source="uia",
            degraded=False, scan_ms=120.0, window_rect=(0, 0, 1280, 720),
            bounds=(0, 0, 1280, 720), reason="",
            elements=[
                SimpleNamespace(role="text", name="This site can't be reached",
                                 value="", focused=False, protected=False,
                                 enabled=True, interactable=False),
                SimpleNamespace(role="button", name="Reload", value="",
                                 focused=True, protected=False,
                                 enabled=True, interactable=True),
            ],
            windows=[("chrome.exe", "Google Chrome")],
        )
        with patch("core.computer_use.with_app_permission",
                   side_effect=lambda **kwargs: kwargs["run"]()), \
             patch("core.screenview.front_windows",
                   return_value=[(1234, "chrome.exe", "Google Chrome")]), \
             patch("core.screenview.look", return_value=view), \
             patch.object(diagnostics, "_process_details", return_value=["process ok"]):
            result = diagnostics.diagnostics({"mode": "browser", "target_app": "chrome.exe"})
        self.assertIn("Visible browser error indicators", result)
        self.assertIn("Inspected app: chrome.exe", result)

    def test_browser_debug_is_read_only_and_runs_native_cdp_diagnostics(self):
        view = SimpleNamespace(
            app="python.exe", title="JERVIS", pid=99, source="uia",
            degraded=False, scan_ms=10.0, window_rect=(0, 0, 800, 600),
            bounds=(0, 0, 800, 600), reason="", elements=[], windows=[],
        )
        with patch.object(diagnostics, "_screen_diagnostics",
                          return_value=(["Foreground: python.exe"], view)), \
             patch.object(diagnostics, "_process_details", return_value=["process ok"]), \
             patch.object(diagnostics, "_browser_process_report",
                          return_value=["chrome: 2 process(es)"]), \
             patch.object(diagnostics, "_browser_window_report",
                          return_value=["Chrome window inspected without focus change"]), \
             patch.object(diagnostics, "_browser_event_log_report",
                          return_value=["Browser crash history: clean"]), \
             patch("actions.browser_debugger.inspect_existing_browser",
                   return_value=["Native Chromium DevTools: NOT EXPOSED"]) as cdp:
            result = diagnostics._diagnostics_unchecked({"mode": "browser_debug"})
        cdp.assert_called_once()
        self.assertIn("Explicit browser-debug command", result)
        self.assertIn("Chrome window inspected without focus change", result)
        self.assertIn("Native Chromium DevTools: NOT EXPOSED", result)
        self.assertIn("no clicks, typing, navigation", result)

    def test_explicit_browser_debug_mode_needs_no_second_permission_prompt(self):
        with patch.object(diagnostics, "_diagnostics_unchecked",
                          return_value="browser debug report") as build, \
             patch("core.computer_use.with_app_permission") as gate:
            result = diagnostics.diagnostics({"mode": "browser_debug"})
        self.assertEqual(result, "browser debug report")
        gate.assert_not_called()
        self.assertEqual(build.call_args.kwargs["approved_app"], "")

    def test_app_debug_reports_native_desktop_diagnostics(self):
        view = SimpleNamespace(
            app="notepad.exe", title="Untitled - Notepad", pid=222,
            source="uia", degraded=False, scan_ms=12.0,
            window_rect=(0, 0, 900, 700), bounds=(0, 0, 1920, 1080),
            reason="", elements=[], windows=[("notepad.exe", "Untitled - Notepad")],
        )
        with patch("core.computer_use.with_app_permission",
                   side_effect=lambda **kwargs: kwargs["run"]()), \
             patch.object(diagnostics, "_screen_diagnostics",
                          return_value=(["Inspected app: notepad.exe"], view)), \
             patch.object(diagnostics, "_process_details", return_value=["process ok"]), \
             patch.object(diagnostics, "_application_window_report",
                          return_value=["App window (notepad.exe): controls=2"]) as report:
            result = diagnostics.diagnostics({"mode": "app_debug", "target_app": "notepad.exe"})
        report.assert_called_once()
        self.assertIn("Explicit app-debug command", result)
        self.assertIn("App window (notepad.exe)", result)

    def test_browser_mode_inspects_background_browser_without_focus_change(self):
        foreground = SimpleNamespace(
            app="python.exe", title="JERVIS", pid=99, source="self",
            degraded=True, scan_ms=1.0, window_rect=(0, 0, 800, 600),
            bounds=(0, 0, 800, 600), reason="assistant window is in front",
            elements=[], windows=[("chrome.exe", "Browser error - Google Chrome")],
        )
        browser_view = SimpleNamespace(
            app="chrome.exe", title="Browser error - Google Chrome", pid=123,
            source="uia", degraded=False, reason="",
            elements=[SimpleNamespace(role="text", name="This site can't be reached",
                                      value="", protected=False)],
        )
        with patch("core.computer_use.with_app_permission",
                   side_effect=lambda **kwargs: kwargs["run"]()), \
             patch.object(diagnostics, "_screen_diagnostics",
                          return_value=(["Foreground: python.exe"], foreground)), \
             patch.object(diagnostics, "_process_details", return_value=["process ok"]), \
             patch.object(diagnostics, "_browser_process_report",
                          return_value=["chrome: 3 process(es)"]), \
             patch("core.screenview.front_windows",
                   return_value=[(123, "chrome.exe", "Browser error - Google Chrome")]), \
             patch("core.screenview.look", return_value=browser_view) as inspect_window:
            result = diagnostics.diagnostics({"mode": "browser"})
        inspect_window.assert_called_once_with(
            budget_s=2.5, allow_ocr=False, target_pid=123,
            target_title="Browser error - Google Chrome"
        )
        self.assertIn("Visible page error indicators", result)
        self.assertIn("without activating them", result)
        self.assertIn("chrome: 3 process(es)", result)

    def test_invalid_mode_is_rejected(self):
        result = diagnostics.diagnostics({"mode": "repair_everything"})
        self.assertIn("status=failed", result)
        self.assertIn("mode must be", result)


    def test_browser_process_report_includes_memory_threads_and_cpu_time(self):
        class FakeProcess:
            info = {"pid": 77, "name": "chrome.exe", "status": "running"}
            def oneshot(self):
                from contextlib import nullcontext
                return nullcontext()
            def memory_info(self):
                return SimpleNamespace(rss=125 * 1024 * 1024)
            def num_threads(self):
                return 23
            def cpu_times(self):
                return SimpleNamespace(user=4.0, system=1.5)

        fake_psutil = SimpleNamespace(
            process_iter=lambda _attrs: [FakeProcess()],
            virtual_memory=lambda: SimpleNamespace(percent=65, available=2 * 1024**3),
            NoSuchProcess=type("NoSuchProcess", (Exception,), {}),
            AccessDenied=type("AccessDenied", (Exception,), {}),
            ZombieProcess=type("ZombieProcess", (Exception,), {}),
        )
        with patch.dict(sys.modules, {"psutil": fake_psutil}):
            report = "\\n".join(diagnostics._browser_process_report())
        self.assertIn("memory=125.0 MB", report)
        self.assertIn("threads=23", report)
        self.assertIn("cumulative_cpu=5.5s", report)
        self.assertIn("System memory during browser diagnosis", report)

    def test_browser_event_log_report_reads_only_crash_and_hang_event_ids(self):
        completed = SimpleNamespace(returncode=0, stdout="", stderr="")
        with patch.object(diagnostics.platform, "system", return_value="Windows"):
            with patch.object(diagnostics.subprocess, "run", return_value=completed) as run:
                rows = diagnostics._browser_event_log_report()
        command = run.call_args.args[0][-1]
        self.assertIn("Get-WinEvent", command)
        self.assertIn("Id=@(1000,1001,1002,33)", command)
        self.assertIn("chrome.exe", command)
        self.assertIn("no matching crash/hang events", "\n".join(rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
