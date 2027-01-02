"""Field-readback focus safety tests."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class FieldReadbackFocusTests(unittest.TestCase):
    def test_readback_does_not_select_all_in_assistant_window(self):
        with patch.object(screenact, "_HAS_PYPERCLIP", True), patch.object(
            screenact, "_self_has_keyboard", return_value=True
        ):
            self.assertIsNone(screenact.field_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
