"""Mouse drag cleanup tests: a failed move must still release the button."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class DragCleanupTests(unittest.TestCase):
    fake_pyautogui = types.ModuleType("pyautogui")
    for _name in ("mouseDown", "mouseUp", "moveTo"):
        setattr(fake_pyautogui, _name, Mock())

    def setUp(self):
        self.fake = type(self).fake_pyautogui
        for name in ("mouseDown", "mouseUp", "moveTo"):
            method = getattr(self.fake, name)
            method.reset_mock()
            method.side_effect = None
        patcher = patch.dict(sys.modules, {"pyautogui": self.fake})
        patcher.start()
        self.addCleanup(patcher.stop)

    def _targets(self):
        return (
            screenact.Point(10, 10, origin="test", label="start"),
            screenact.Point(100, 100, origin="test", label="end"),
        )

    def test_drag_releases_left_button_when_pointer_move_fails(self):
        start, end = self._targets()
        self.fake.moveTo.side_effect = RuntimeError("pointer injection failed")
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_resolve", side_effect=[(start, None), (end, None)]
        ), patch.object(screenact, "_lands_on_self", return_value=False), patch.object(
            screenact, "_place"
        ), patch.object(screenact.time, "sleep"):
            result = screenact.drag(start, end, duration=0.1)

        self.assertFalse(result.ok)
        self.fake.mouseDown.assert_called_once_with(button="left")
        self.fake.mouseUp.assert_called_once_with(button="left")

    def test_drag_attempts_release_when_mouse_down_raises(self):
        start, end = self._targets()
        self.fake.mouseDown.side_effect = RuntimeError("mouse press injection failed")
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_resolve", side_effect=[(start, None), (end, None)]
        ), patch.object(screenact, "_lands_on_self", return_value=False), patch.object(
            screenact, "_place"
        ), patch.object(screenact.time, "sleep"):
            result = screenact.drag(start, end, duration=0.1)

        self.assertFalse(result.ok)
        self.fake.mouseDown.assert_called_once_with(button="left")
        self.fake.mouseUp.assert_called_once_with(button="left")

    def test_drag_releases_left_button_after_success(self):
        start, end = self._targets()
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_resolve", side_effect=[(start, None), (end, None)]
        ), patch.object(screenact, "_lands_on_self", return_value=False), patch.object(
            screenact, "_place"
        ), patch.object(screenact.time, "sleep"):
            result = screenact.drag(start, end, duration=0.1)

        self.assertTrue(result.ok)
        self.fake.mouseDown.assert_called_once_with(button="left")
        self.fake.mouseUp.assert_called_once_with(button="left")


if __name__ == "__main__":
    unittest.main(verbosity=2)
