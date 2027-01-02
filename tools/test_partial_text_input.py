"""Windows partial text-input regression tests."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class PartialTextInputTests(unittest.TestCase):
    def test_partial_windows_send_does_not_retry_entire_text_via_clipboard(self):
        partial = "PARTIAL_INPUT: Windows accepted 5 of 64 input records (error 5)"
        with patch.object(screenact, "_OS", "windows"), patch.object(
            screenact, "_type_windows", return_value=partial
        ), patch.object(screenact, "_paste") as paste:
            method, error = screenact._deliver_text("hello world")

        self.assertEqual(method, "")
        self.assertIn("accepted 5 of 64", error)
        paste.assert_not_called()

    def test_non_partial_windows_failure_can_still_use_clipboard_fallback(self):
        with patch.object(screenact, "_OS", "windows"), patch.object(
            screenact, "_type_windows", return_value="Windows input API unavailable"
        ), patch.object(screenact, "_paste", return_value=None) as paste:
            method, error = screenact._deliver_text("hello world")

        self.assertEqual(method, "clipboard")
        self.assertEqual(error, "")
        paste.assert_called_once_with("hello world")


if __name__ == "__main__":
    unittest.main(verbosity=2)
