"""Tests for app-scoped desktop permissions; no real input is sent."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import computer_use


class ComputerUsePermissionTests(unittest.TestCase):
    def setUp(self):
        computer_use.reset_session_permissions()

    def tearDown(self):
        computer_use.reset_session_permissions()

    def test_first_access_waits_for_real_ui_confirmation(self):
        with patch("core.screenview.front_windows", return_value=[
            (123, "chrome.exe", "Example - Google Chrome")
        ]), patch("core.screenview._foreground",
                  return_value=("python.exe", "JARVIS", 999, 1)), \
             patch("core.screenview.is_own_pid", return_value=True), \
             patch("core.confirm.pending_title", return_value=""), \
             patch("core.confirm.request", return_value="[CONFIRMATION_PENDING]") as request:
            run = unittest.mock.Mock(return_value="screen read completed")
            result = computer_use.with_app_permission(
                action="screen_read", target_app="Chrome",
                player=None, run=run,
            )

        self.assertIn("CONFIRMATION_PENDING", result)
        run.assert_not_called()
        request.assert_called_once()
        self.assertEqual(request.call_args.kwargs["title"], "Allow JARVIS to access Google Chrome?")
        self.assertIn("this JARVIS session", request.call_args.kwargs["detail"])
        self.assertTrue(callable(request.call_args.kwargs["run"]))

    def test_approval_grants_only_that_app_for_current_session(self):
        captured = {}
        def ask(**kwargs):
            captured.update(kwargs)
            return "[CONFIRMATION_PENDING]"

        with patch("core.screenview.front_windows", return_value=[
            (123, "chrome.exe", "Example - Google Chrome")
        ]), patch("core.screenview._foreground",
                  return_value=("python.exe", "JARVIS", 999, 1)), \
             patch("core.screenview.is_own_pid", return_value=True), \
             patch("core.confirm.pending_title", return_value=""), \
             patch("core.confirm.request", side_effect=ask):
            first_run = unittest.mock.Mock(return_value="clicked")
            result = computer_use.with_app_permission(
                action="screen_click", target_app="Chrome",
                player=None, run=first_run,
            )
            self.assertIn("CONFIRMATION_PENDING", result)
            first_run.assert_not_called()
            approved_result = captured["run"]()
            self.assertEqual(approved_result, "clicked")
            first_run.assert_called_once()

            second_run = unittest.mock.Mock(return_value="typed")
            result2 = computer_use.with_app_permission(
                action="type", target_app="Chrome",
                player=None, run=second_run,
            )

        self.assertEqual(result2, "typed")
        second_run.assert_called_once()
        self.assertEqual(len(computer_use.allowed_apps()), 1)

    def test_focus_window_routes_app_name_into_permission_scope(self):
        # focus_window identifies the requested application as app_name;
        # all other desktop actions normally identify it as target_app.
        # The permission gate must see the same explicit app identity.
        import importlib
        control = importlib.import_module("actions.computer_control")
        with patch("core.computer_use.with_app_permission",
                   return_value="routed") as gate, \
             patch.object(control, "_computer_control_impl",
                          return_value="focused"):
            result = control.computer_control(
                {"action": "focus_window", "app_name": "Chrome"},
                player=None,
            )

        self.assertEqual(result, "routed")
        self.assertEqual(
            gate.call_args.kwargs["target_app"],
            "Chrome",
        )

    def test_targeted_screen_click_is_the_approved_operation(self):
        import importlib
        control = importlib.import_module("actions.computer_control")
        with patch("core.computer_use.with_app_permission",
                   return_value="[CONFIRMATION_PENDING]") as gate, \
             patch.object(control, "_computer_control_impl",
                          return_value="clicked") as implementation:
            result = control.computer_control(
                {
                    "action": "screen_click",
                    "description": "New tab",
                    "target_app": "Chrome",
                },
                player=None,
            )

            self.assertIn("CONFIRMATION_PENDING", result)
            self.assertEqual(gate.call_args.kwargs["action"], "screen_click")
            self.assertEqual(gate.call_args.kwargs["target_app"], "Chrome")
            # Resolve while the fake implementation is still patched, just as
            # the real confirmation worker runs after the user approves.
            approved_result = gate.call_args.kwargs["run"]()
            self.assertEqual(approved_result, "clicked")
            self.assertEqual(
                implementation.call_args.args[0]["action"],
                "screen_click",
            )
            self.assertEqual(
                implementation.call_args.args[0]["target_app"],
                "Chrome",
            )

    def test_named_click_accepts_target_alias_and_explicit_app_alias(self):
        import importlib
        control = importlib.import_module("actions.computer_control")
        captured = {}

        def gate(**kwargs):
            captured.update(kwargs)
            return kwargs["run"]()

        with patch("core.computer_use.with_app_permission", side_effect=gate), \
             patch.object(control, "_computer_control_impl",
                          side_effect=lambda params, **kwargs: params.get("description", "")):
            result = control.computer_control(
                {"action": "click", "target": "New tab", "app": "Google Chrome"},
                player=None,
            )

        self.assertEqual(result, "New tab")
        self.assertEqual(captured["target_app"], "Google Chrome")

    def test_named_screen_action_carries_permission_inferred_app_into_execution(self):
        import importlib
        control = importlib.import_module("actions.computer_control")
        captured = {}

        def gate(**kwargs):
            captured.update(kwargs)
            return kwargs["run"]()

        with patch("core.computer_use._resolve_app",
                   return_value=("chrome", "Google Chrome", "chrome.exe")), \
             patch("core.computer_use.with_app_permission", side_effect=gate), \
             patch.object(control, "_computer_control_impl",
                          side_effect=lambda params, **kwargs: params.get("target_app", "")):
            result = control.computer_control(
                {"action": "screen_click", "description": "New tab"},
                player=None,
            )

        self.assertEqual(result, "chrome.exe")
        self.assertEqual(captured["target_app"], "chrome.exe")

    def test_chrome_display_name_and_executable_share_one_permission_key(self):
        self.assertEqual(computer_use._app_key("Google Chrome"),
                         computer_use._app_key("chrome.exe"))
        self.assertEqual(computer_use._app_key("Microsoft Edge"),
                         computer_use._app_key("msedge.exe"))
        self.assertEqual(computer_use._app_key("Mozilla Firefox"),
                         computer_use._app_key("firefox.exe"))

    def test_name_approval_is_reused_when_later_detected_as_exe(self):
        captured = {}

        def ask(**kwargs):
            captured.update(kwargs)
            return "[CONFIRMATION_PENDING]"

        with patch("core.screenview.front_windows", return_value=[]), \
             patch("core.screenview._foreground",
                   return_value=("python.exe", "JARVIS", 999, 1)), \
             patch("core.screenview.is_own_pid", return_value=True), \
             patch("core.confirm.pending_title", return_value=""), \
             patch("core.confirm.request", side_effect=ask) as request:
            first_run = unittest.mock.Mock(return_value="focused")
            result = computer_use.with_app_permission(
                action="focus_window", target_app="Chrome",
                player=None, run=first_run,
            )
            self.assertIn("CONFIRMATION_PENDING", result)
            captured["run"]()
            first_run.assert_called_once()

            # A subsequent screen action may infer the foreground process
            # instead of receiving target_app from the model. chrome.exe and
            # the previously approved name Chrome must resolve identically.
            with patch("core.screenview.front_windows", return_value=[
                (123, "chrome.exe", "New Tab - Google Chrome")
            ]):
                second_run = unittest.mock.Mock(return_value="clicked")
                second_result = computer_use.with_app_permission(
                    action="screen_click", target_app="",
                    player=None, run=second_run,
                )

        self.assertEqual(second_result, "clicked")
        second_run.assert_called_once()
        request.assert_called_once()

    def test_permission_for_one_app_does_not_authorize_another(self):
        captured = []
        def ask(**kwargs):
            captured.append(kwargs)
            return "[CONFIRMATION_PENDING]"

        with patch("core.screenview.front_windows", return_value=[
            (123, "chrome.exe", "Chrome"),
            (456, "firefox.exe", "Firefox"),
        ]), patch("core.screenview._foreground",
                  return_value=("python.exe", "JARVIS", 999, 1)), \
             patch("core.screenview.is_own_pid", return_value=True), \
             patch("core.confirm.pending_title", return_value=""), \
             patch("core.confirm.request", side_effect=ask):
            chrome_run = unittest.mock.Mock(return_value="ok")
            computer_use.with_app_permission(
                action="screen_read", target_app="Chrome",
                player=None, run=chrome_run,
            )
            captured[0]["run"]()
            firefox_run = unittest.mock.Mock(return_value="ok")
            result = computer_use.with_app_permission(
                action="screen_read", target_app="Firefox",
                player=None, run=firefox_run,
            )

        self.assertIn("CONFIRMATION_PENDING", result)
        firefox_run.assert_not_called()
        self.assertEqual(len(captured), 2)

    def test_non_desktop_action_does_not_prompt(self):
        run = unittest.mock.Mock(return_value="generated data")
        result = computer_use.with_app_permission(
            action="random_data", target_app="Chrome",
            player=None, run=run,
        )
        self.assertEqual(result, "generated data")
        run.assert_called_once()

    def test_user_can_revoke_one_approved_app(self):
        with computer_use._LOCK:
            computer_use._SESSION_ALLOWED.add(computer_use._app_key("chrome.exe"))
            computer_use._SESSION_ALLOWED.add(computer_use._app_key("firefox.exe"))
        self.assertTrue(computer_use.revoke_app("Chrome.exe"))
        self.assertEqual(computer_use.allowed_apps(), (computer_use._app_key("firefox.exe"),))
        self.assertFalse(computer_use.revoke_app("chrome.exe"))

    def test_revoke_all_clears_every_session_approval(self):
        with computer_use._LOCK:
            computer_use._SESSION_ALLOWED.update({
                computer_use._app_key("chrome.exe"), computer_use._app_key("firefox.exe")
            })
        self.assertEqual(computer_use.revoke_all(), 2)
        self.assertEqual(computer_use.allowed_apps(), ())

    def test_unknown_app_fails_closed(self):
        with patch("core.screenview.front_windows", return_value=[]), \
             patch("core.screenview._foreground", return_value=("", "", 0, None)):
            run = unittest.mock.Mock(return_value="should not run")
            result = computer_use.with_app_permission(
                action="screen_read", player=None, run=run,
            )
        self.assertIn("status=failed", result)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
