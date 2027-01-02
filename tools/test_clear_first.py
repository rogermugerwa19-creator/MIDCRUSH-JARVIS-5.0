"""Regression tests: never type into a field if clear-first did not clear it."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class ClearFirstTests(unittest.TestCase):
    def setUp(self):
        self.target = object()
        self.patches = [
            patch.object(screenact, "available", return_value=(True, "")),
            patch.object(screenact, "_resolve", return_value=(
                screenact.Point(10, 10, origin="element", label="Search"), None
            )),
            patch.object(screenact, "click", return_value=screenact.Act(
                ok=True, action="click"
            )),
            patch.object(screenact, "time"),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_does_not_type_when_select_all_fails(self):
        failed = screenact.Act(ok=False, action="press", error="keyboard unavailable")
        with patch.object(screenact, "press", return_value=failed), patch.object(
            screenact, "_deliver_text"
        ) as deliver:
            result = screenact.type_text("replacement", target=self.target, clear_first=True)
        self.assertFalse(result.ok)
        self.assertIn("could not be selected", result.error)
        deliver.assert_not_called()

    def test_does_not_type_when_delete_fails(self):
        selected = screenact.Act(ok=True, action="press")
        failed = screenact.Act(ok=False, action="press", error="delete was blocked")
        with patch.object(screenact, "press", side_effect=[selected, failed]), patch.object(
            screenact, "_deliver_text"
        ) as deliver:
            result = screenact.type_text("replacement", target=self.target, clear_first=True)
        self.assertFalse(result.ok)
        self.assertIn("could not be cleared", result.error)
        deliver.assert_not_called()

    def test_types_only_after_select_all_and_delete_succeed(self):
        selected = screenact.Act(ok=True, action="press")
        deleted = screenact.Act(ok=True, action="press")
        with patch.object(screenact, "press", side_effect=[selected, deleted]) as press, patch.object(
            screenact, "_deliver_text", return_value=("unicode", "")
        ) as deliver:
            result = screenact.type_text("replacement", target=self.target, clear_first=True)
        self.assertTrue(result.ok)
        self.assertEqual(press.call_args_list[0].args, ("ctrl+a",))
        self.assertEqual(press.call_args_list[1].args, ("delete",))
        deliver.assert_called_once_with("replacement")


if __name__ == "__main__":
    unittest.main(verbosity=2)
