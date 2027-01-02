"""Modifier cleanup regression tests for desktop clicks."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class ModifierCleanupTests(unittest.TestCase):
    # screenact's lazy import proxy caches the module. Reuse one stub across
    # test cases so each test resets the same cached object.
    fake_pyautogui = types.ModuleType("pyautogui")
    fake_pyautogui.keyDown = Mock()
    fake_pyautogui.keyUp = Mock()

    def setUp(self):
        self.fake_pyautogui = type(self).fake_pyautogui
        self.fake_pyautogui.keyDown.reset_mock()
        self.fake_pyautogui.keyUp.reset_mock()
        self.fake_pyautogui.keyDown.side_effect = None
        self.fake_pyautogui.keyUp.side_effect = None
        # Patch LazyModule's cache too; sys.modules alone cannot replace a
        # module already resolved by the proxy.
        proxy = screenact.pyautogui
        previous = object.__getattribute__(proxy, "_module")
        object.__setattr__(proxy, "_module", self.fake_pyautogui)
        self.addCleanup(lambda: object.__setattr__(proxy, "_module", previous))
        self.modules_patch = patch.dict(sys.modules, {"pyautogui": self.fake_pyautogui})
        self.modules_patch.start()
        self.addCleanup(self.modules_patch.stop)

    def test_releases_first_modifier_if_second_keydown_fails(self):
        self.fake_pyautogui.keyDown.side_effect = [None, RuntimeError("injection failed")]
        with patch.object(screenact, "_OS", "windows"):
            with self.assertRaisesRegex(RuntimeError, "injection failed"):
                screenact._hold_keys(["ctrl", "shift"])

        self.assertEqual(
            self.fake_pyautogui.keyDown.call_args_list,
            [call("ctrl"), call("shift")],
        )
        self.fake_pyautogui.keyUp.assert_called_once_with("ctrl")

    def test_no_release_needed_when_first_modifier_fails(self):
        self.fake_pyautogui.keyDown.side_effect = RuntimeError("blocked")
        with patch.object(screenact, "_OS", "windows"):
            with self.assertRaisesRegex(RuntimeError, "blocked"):
                screenact._hold_keys(["ctrl", "shift"])
        self.fake_pyautogui.keyUp.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
