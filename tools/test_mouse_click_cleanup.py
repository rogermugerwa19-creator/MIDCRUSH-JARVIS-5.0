"""Mouse click cleanup tests: every press gets a mouse-up attempt."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class ClickCleanupTests(unittest.TestCase):
    fake_pyautogui = types.ModuleType("pyautogui")
    fake_pyautogui.mouseDown = Mock()
    fake_pyautogui.mouseUp = Mock()

    def setUp(self):
        self.fake = type(self).fake_pyautogui
        for name in ("mouseDown", "mouseUp"):
            method = getattr(self.fake, name)
            method.reset_mock()
            method.side_effect = None
        # Patch LazyModule's cache too. Otherwise a previous test may have
        # resolved the real module and this test could click the real desktop.
        proxy = screenact.pyautogui
        previous = object.__getattribute__(proxy, "_module")
        object.__setattr__(proxy, "_module", self.fake)
        self.addCleanup(lambda: object.__setattr__(proxy, "_module", previous))
        patcher = patch.dict(sys.modules, {"pyautogui": self.fake})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_mouse_up_is_attempted_when_mouse_down_raises(self):
        self.fake.mouseDown.side_effect = RuntimeError("input blocked")
        with self.assertRaisesRegex(RuntimeError, "input blocked"):
            screenact._deliver_click("left")
        self.fake.mouseUp.assert_called_once_with(button="left")

    def test_each_click_has_a_matching_release(self):
        with patch.object(screenact.time, "sleep"):
            screenact._deliver_click("right", clicks=3)
        self.assertEqual(self.fake.mouseDown.call_args_list, [
            call(button="right"), call(button="right"), call(button="right")
        ])
        self.assertEqual(self.fake.mouseUp.call_args_list, [
            call(button="right"), call(button="right"), call(button="right")
        ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
