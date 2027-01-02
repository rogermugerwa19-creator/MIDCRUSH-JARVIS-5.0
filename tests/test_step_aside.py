import unittest
from unittest.mock import patch

from core import screenact


class StepAsideTests(unittest.TestCase):
    def test_uses_foreground_owner_then_first_non_jarvis_window(self):
        windows = [(4321, "notepad.exe", "Untitled - Notepad")]

        with patch.object(screenact, "_OS", "windows"), \
             patch("core.screenview.foreground_pid", return_value=1234), \
             patch("core.screenview.is_own_pid", side_effect=lambda pid: int(pid) == 1234), \
             patch("core.screenview.front_windows", return_value=windows), \
             patch.object(screenact, "focus_window", return_value=screenact.Act(
                 ok=True, action="focus_window", target="Notepad"
             )) as focus:
            self.assertTrue(screenact.step_aside())

        focus.assert_called_once_with(4321, "notepad.exe", "Untitled - Notepad")

    def test_does_not_switch_when_another_app_already_owns_foreground(self):
        with patch.object(screenact, "_OS", "windows"), \
             patch("core.screenview.foreground_pid", return_value=4321), \
             patch("core.screenview.is_own_pid", return_value=False), \
             patch("core.screenview.front_windows") as windows, \
             patch.object(screenact, "focus_window") as focus:
            self.assertFalse(screenact.step_aside())

        windows.assert_not_called()
        focus.assert_not_called()

    def test_returns_false_when_no_other_window_is_available(self):
        with patch.object(screenact, "_OS", "windows"), \
             patch("core.screenview.foreground_pid", return_value=1234), \
             patch("core.screenview.is_own_pid", side_effect=lambda pid: int(pid) == 1234), \
             patch("core.screenview.front_windows", return_value=[]), \
             patch.object(screenact, "focus_window") as focus:
            self.assertFalse(screenact.step_aside())

        focus.assert_not_called()


if __name__ == "__main__":
    unittest.main()
