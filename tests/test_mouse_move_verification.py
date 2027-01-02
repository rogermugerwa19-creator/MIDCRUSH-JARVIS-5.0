import unittest
from types import SimpleNamespace
from unittest.mock import patch

from actions import computer_control


class MouseMoveVerificationTests(unittest.TestCase):
    def _focus_guard(self):
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        return (
            patch.object(computer_control, "_guard_active_desktop", return_value=(view, "")),
            patch("core.screen_agent._foreground_matches", return_value=(True, "")),
        )

    def test_successful_windows_pointer_readback_is_reported_done(self):
        guard, foreground = self._focus_guard()
        with guard, foreground, patch(
            "core.screenact.move_pointer", return_value=SimpleNamespace(ok=True)
        ):
            result = computer_control._move(420, 260)

        self.assertIn("status=done", result)
        self.assertIn("operation=mouse_move", result)
        self.assertIn("verification=", result)

    def test_failed_pointer_actuation_is_not_reported_done(self):
        guard, foreground = self._focus_guard()
        with guard, foreground, patch(
            "core.screenact.move_pointer",
            return_value=SimpleNamespace(ok=False, error="off target"),
        ):
            result = computer_control._move(420, 260)

        self.assertIn("status=failed", result)
        self.assertNotIn("status=done", result)


if __name__ == "__main__":
    unittest.main()
