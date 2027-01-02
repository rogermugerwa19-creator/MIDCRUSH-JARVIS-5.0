"""Native desktop-app diagnostics and failure inspection regression tests."""
from __future__ import annotations

import sys
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import computer_control


class NativeAppDebugTests(unittest.TestCase):

    def test_event_log_query_is_scoped_to_approved_executable(self):
        from actions import diagnostics
        payload = [{
            "Id": 1002,
            "TimeCreated": "2026-12-27T12:00:00",
            "ProviderName": "Application Hang",
            "Message": "notepad.exe stopped responding",
        }]
        completed = type("Completed", (), {
            "returncode": 0,
            "stdout": __import__("json").dumps(payload),
            "stderr": "",
        })()
        with patch("core.screenview._OS", "windows"), patch(
            "actions.diagnostics.subprocess.run", return_value=completed
        ) as run:
            rows = diagnostics._application_event_log_report(
                r"C:\\Windows\\System32\\notepad.exe"
            )
        self.assertTrue(any("Event 1002" in row for row in rows))
        args, kwargs = run.call_args
        self.assertIn("Get-WinEvent", args[0][-1])
        self.assertIn("Id=@(1000,1001,1002,33)", args[0][-1])
        self.assertEqual(kwargs["env"]["JERVIS_DIAG_TARGET"], "notepad.exe")
        self.assertEqual(kwargs["timeout"], 7)

    def test_event_log_query_rejects_untrusted_executable_name(self):
        from actions import diagnostics
        with patch("core.screenview._OS", "windows"), patch(
            "actions.diagnostics.subprocess.run"
        ) as run:
            rows = diagnostics._application_event_log_report(
                "notepad.exe; Remove-Item *"
            )
        run.assert_not_called()
        self.assertTrue(any("not safely identified" in row for row in rows))

    def test_event_log_query_timeout_is_reported_without_changes(self):
        import subprocess
        from actions import diagnostics
        with patch("core.screenview._OS", "windows"), patch(
            "actions.diagnostics.subprocess.run",
            side_effect=subprocess.TimeoutExpired("powershell.exe", 7),
        ):
            rows = diagnostics._application_event_log_report("notepad.exe")
        self.assertTrue(any("timed out after 7 seconds" in row for row in rows))


    def test_process_inventory_matches_executable_basename_only(self):
        from types import SimpleNamespace
        from actions import diagnostics
        from core import appidentity
        processes = [
            SimpleNamespace(pid=71, info={"pid": 71, "name": "notepad.exe"}),
            SimpleNamespace(pid=72, info={"pid": 72, "name": "NOTEPAD.EXE"}),
            SimpleNamespace(pid=73, info={"pid": 73, "name": "explorer.exe"}),
        ]
        fake_psutil = SimpleNamespace(
            process_iter=lambda _attrs: processes,
            NoSuchProcess=type("NoSuchProcess", (Exception,), {}),
            AccessDenied=type("AccessDenied", (Exception,), {}),
        )
        with patch.object(appidentity, "_PSUTIL", True), patch.object(
            appidentity, "psutil", fake_psutil
        ):
            pids, total = diagnostics._application_process_ids(
                r"C:\\Windows\\System32\\notepad.exe"
            )
        self.assertEqual(pids, [71, 72])
        self.assertEqual(total, 2)

    def test_app_without_visible_window_still_checks_event_history(self):
        from actions import diagnostics
        with patch("core.screenview._OS", "windows"), patch(
            "core.screenview.front_windows", return_value=[]
        ), patch.object(
            diagnostics, "_application_process_ids", return_value=([], 0)
        ), patch.object(
            diagnostics, "_application_process_health", return_value=[]
        ), patch.object(
            diagnostics, "_application_event_log_report",
            return_value=["Event 1002: previous app hang found"]
        ) as events:
            rows = diagnostics._application_window_report(
                current_view=None, allowed_process="notepad.exe"
            )
        events.assert_called_once_with("notepad.exe")
        self.assertTrue(any("no visible window" in row for row in rows))
        self.assertTrue(any("previous app hang found" in row for row in rows))


    def test_app_window_inspection_requires_exact_executable_match(self):
        from actions import diagnostics
        from core import screenview
        windows = [
            (901, "notepad-helper.exe", "Helper Notes"),
            (902, "NOTEPAD.EXE", "Notes"),
        ]
        with patch("core.screenview._OS", "windows"), patch(
            "core.screenview.front_windows", return_value=windows
        ), patch.object(
            screenview, "is_own_pid", return_value=False
        ), patch.object(
            screenview, "look", return_value=SimpleNamespace(
                elements=[], source="uia", degraded=False, reason=""
            )
        ) as inspect, patch.object(
            diagnostics, "_application_process_ids", return_value=([], 0)
        ), patch.object(
            diagnostics, "_application_process_health", return_value=[]
        ), patch.object(
            diagnostics, "_application_event_log_report", return_value=[]
        ):
            rows = diagnostics._application_window_report(
                current_view=None, allowed_process="notepad.exe"
            )
        self.assertEqual(inspect.call_count, 1)
        self.assertEqual(inspect.call_args.kwargs["target_pid"], 902)
        self.assertTrue(any("App window (NOTEPAD.EXE" in row for row in rows))
        self.assertFalse(any("Helper Notes" in row for row in rows))

    def test_screen_diagnostics_requires_exact_executable_not_window_title(self):
        from actions import diagnostics
        from core import screenview
        view = SimpleNamespace(
            app="notepad.exe", title="Untitled - Notepad", pid=902,
            source="uia", degraded=False, scan_ms=4, window_rect=None,
            bounds=None, reason="", elements=[]
        )
        windows = [
            (901, "notepad-helper.exe", "Helper - Notepad"),
            (902, "NOTEPAD.EXE", "Untitled - Notepad"),
        ]
        with patch("core.screenview._OS", "windows"), patch.object(
            screenview, "front_windows", return_value=windows
        ), patch.object(screenview, "look", return_value=view) as inspect:
            rows, selected = diagnostics._screen_diagnostics(
                target_app=r"C:\\Windows\\System32\\notepad.exe"
            )
        self.assertIs(selected, view)
        inspect.assert_called_once()
        self.assertEqual(inspect.call_args.kwargs["target_pid"], 902)
        self.assertTrue(any("Inspected app: notepad.exe" in row for row in rows))

    def test_screen_diagnostics_refuses_title_only_match(self):
        from actions import diagnostics
        from core import screenview
        windows = [
            (901, "notepad-helper.exe", "Helper - Notepad"),
            (903, "notes.exe", "Notepad - project notes"),
        ]
        with patch("core.screenview._OS", "windows"), patch.object(
            screenview, "front_windows", return_value=windows
        ), patch.object(screenview, "look") as inspect:
            rows, selected = diagnostics._screen_diagnostics(
                target_app="notepad.exe"
            )
        self.assertIsNone(selected)
        inspect.assert_not_called()
        self.assertTrue(any("no visible window for the approved executable" in row for row in rows))

    def test_app_window_inspection_fails_closed_without_approved_identity(self):
        from actions import diagnostics
        with patch("core.screenview.front_windows") as windows, patch(
            "actions.diagnostics.subprocess.run"
        ) as event_log:
            rows = diagnostics._application_window_report(
                current_view=None, allowed_process=""
            )
        windows.assert_not_called()
        event_log.assert_not_called()
        self.assertTrue(any("could not establish the approved app identity" in row for row in rows))

    def test_diagnose_action_routes_to_app_debug(self):
        with patch("actions.diagnostics.diagnostics",
                   return_value="native app debug report") as run:
            result = computer_control._computer_control_impl(
                {"action": "diagnose", "target_app": "Notepad"}
            )
        self.assertEqual(result, "native app debug report")
        run.assert_called_once_with(
            {"mode": "app_debug", "target_app": "Notepad"}, player=None
        )

    def test_problem_action_queues_read_only_diagnostics_without_retry(self):
        with patch.object(
            computer_control, "_computer_control_impl",
            return_value="status=failed operation=screen_click input_delivered=false"
        ) as action, patch.object(
            computer_control, "_queue_app_diagnostics",
            return_value="Background diagnostics queued; job_id=DBG-0001"
        ) as debug:
            result = computer_control._run_with_app_diagnostics(
                {"action": "screen_click", "target_app": "notepad.exe"},
                response=None, player=None, session_memory=None,
                approved_app="notepad.exe",
            )
        action.assert_called_once()
        debug.assert_called_once_with("notepad.exe", player=None)
        self.assertIn("Background diagnostics queued", result)
        self.assertIn("DBG-0001", result)

    def test_unverified_action_is_queued_for_diagnostics_but_never_repeated(self):
        calls = []

        def fail_once(*args, **kwargs):
            calls.append("action")
            return "status=unverified operation=screen_click input_delivered=true"

        with patch.object(computer_control, "_computer_control_impl",
                          side_effect=fail_once), patch.object(
            computer_control, "_queue_app_diagnostics",
            return_value="Background diagnostics queued; job_id=DBG-0002"
        ) as debug:
            result = computer_control._run_with_app_diagnostics(
                {"action": "screen_click", "target_app": "notepad.exe"},
                response=None, player=None, session_memory=None,
                approved_app="notepad.exe",
            )
        self.assertEqual(calls, ["action"])
        debug.assert_called_once_with("notepad.exe", player=None)
        self.assertIn("DBG-0002", result)

    def test_successful_action_does_not_run_diagnostics(self):
        with patch.object(computer_control, "_computer_control_impl",
                          return_value="status=done operation=screen_click") as action, patch(
            "actions.diagnostics._diagnostics_unchecked"
        ) as debug:
            result = computer_control._run_with_app_diagnostics(
                {"action": "screen_click", "target_app": "notepad.exe"},
                response=None, player=None, session_memory=None,
                approved_app="notepad.exe",
            )
        self.assertIn("status=done", result)
        debug.assert_not_called()


    def test_recovery_plan_for_hung_app_warns_against_repeated_input(self):
        from actions.diagnostics import _application_recovery_guidance
        guidance = "\\n".join(_application_recovery_guidance([
            "window responsiveness: Windows did not receive a response within 900 ms",
        ])).lower()
        self.assertIn("potentially hung", guidance)
        self.assertIn("repeated clicks or keystrokes", guidance)
        self.assertIn("unsaved work may be lost", guidance)

    def test_recovery_plan_for_crash_event_avoids_destructive_reset(self):
        from actions.diagnostics import _application_recovery_guidance
        guidance = "\\n".join(_application_recovery_guidance([
            "Event 1000 | Application Error | app.exe crashed",
        ])).lower()
        self.assertIn("faulting application/module", guidance)
        self.assertIn("do not delete app data", guidance)

    def test_recovery_plan_for_degraded_accessibility_does_not_assume_app_failure(self):
        from actions.diagnostics import _application_recovery_guidance
        guidance = "\\n".join(_application_recovery_guidance([
            "backend=none; degraded=True",
        ])).lower()
        self.assertIn("not proof the app itself is broken", guidance)
        self.assertIn("avoid blind coordinate input", guidance)

    def test_inconclusive_recovery_plan_rejects_reset_as_first_step(self):
        from actions.diagnostics import _application_recovery_guidance
        guidance = "\\n".join(_application_recovery_guidance([
            "No matching crash/hang event records found.",
        ])).lower()
        self.assertIn("no specific crash or hang signature", guidance)
        self.assertIn("do not reset, reinstall", guidance)


if __name__ == "__main__":
    unittest.main()
