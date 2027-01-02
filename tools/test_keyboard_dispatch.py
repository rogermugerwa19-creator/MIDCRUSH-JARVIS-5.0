"""Keyboard dispatch regression tests for Windows shortcut handling."""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class KeyboardDispatchTests(unittest.TestCase):
    fake_pyautogui = types.ModuleType("pyautogui")
    fake_pyautogui.press = Mock()
    fake_pyautogui.hotkey = Mock()

    def setUp(self):
        self.fake = type(self).fake_pyautogui
        for name in ("press", "hotkey"):
            method = getattr(self.fake, name)
            method.reset_mock()
            method.side_effect = None
        # LazyModule caches the real pyautogui module after first use. Patch
        # that cache as well as sys.modules so this test can never send real
        # keyboard input to the user's desktop.
        proxy = screenact.pyautogui
        previous = object.__getattribute__(proxy, "_module")
        object.__setattr__(proxy, "_module", self.fake)
        self.addCleanup(lambda: object.__setattr__(proxy, "_module", previous))
        patcher = patch.dict(sys.modules, {"pyautogui": self.fake})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_key_aliases_cover_common_windows_navigation_keys(self):
        with patch.object(screenact, "_OS", "windows"):
            self.assertEqual(screenact.normalise_key("return"), "enter")
            self.assertEqual(screenact.normalise_key("escape"), "esc")
            self.assertEqual(screenact.normalise_key("ctrl"), "ctrl")
            self.assertEqual(screenact.normalise_key("pgdn"), "pagedown")

    def test_windows_chord_is_not_sent_twice_after_native_delivery(self):
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_self_has_keyboard", return_value=False
        ), patch.object(screenact, "_chord_windows", return_value=True) as native, patch.object(
            screenact.time, "sleep"
        ):
            result = screenact.press("ctrl+shift+n")

        self.assertTrue(result.ok)
        native.assert_called_once_with(["ctrl", "shift", "n"])
        self.fake.hotkey.assert_not_called()
        self.fake.press.assert_not_called()

    def test_fallback_hotkey_receives_normalised_chord(self):
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_self_has_keyboard", return_value=False
        ), patch.object(screenact, "_chord_windows", return_value=False), patch.object(
            screenact.time, "sleep"
        ):
            result = screenact.press("ctrl+shift+n")

        self.assertTrue(result.ok)
        self.fake.hotkey.assert_called_once_with("ctrl", "shift", "n", interval=screenact.CHORD_GAP_S)

    def test_single_key_repeat_count_is_honoured(self):
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_self_has_keyboard", return_value=False
        ), patch.object(screenact, "_chord_windows", return_value=False), patch.object(
            screenact.time, "sleep"
        ):
            result = screenact.press("tab", presses=3)

        self.assertTrue(result.ok)
        self.assertEqual(self.fake.press.call_args_list, [call("tab")] * 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
