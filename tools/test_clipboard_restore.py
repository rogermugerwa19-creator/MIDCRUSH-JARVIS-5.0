"""Regression tests that screen typing restores even an empty clipboard."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class ClipboardRestoreTests(unittest.TestCase):
    def test_field_readback_restores_an_empty_clipboard(self):
        clipboard = SimpleNamespace(
            paste=Mock(side_effect=["", "copied field text"]),
            copy=Mock(),
        )
        keyboard = SimpleNamespace(hotkey=Mock())
        with patch.object(screenact, "_HAS_PYPERCLIP", True), \
             patch.object(screenact, "pyperclip", clipboard), \
             patch.object(screenact, "pyautogui", keyboard), \
             patch.object(screenact.time, "sleep"):
            value = screenact.field_text()
        self.assertEqual(value, "copied field text")
        clipboard.copy.assert_called_once()
        self.assertNotEqual(clipboard.copy.call_args.args[0], "")

    def test_text_paste_restores_an_empty_clipboard(self):
        clipboard = SimpleNamespace(paste=Mock(return_value=""), copy=Mock())
        keyboard = SimpleNamespace(hotkey=Mock())
        with patch.object(screenact, "_HAS_PYPERCLIP", True), \
             patch.object(screenact, "pyperclip", clipboard), \
             patch.object(screenact, "pyautogui", keyboard), \
             patch.object(screenact.time, "sleep"), \
             patch.dict(sys.modules, {"pyperclip": clipboard}):
            result = screenact._paste("hello")
        self.assertIsNone(result)
        clipboard.copy.assert_called_once_with("hello")


if __name__ == "__main__":
    unittest.main(verbosity=2)
