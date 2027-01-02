"""Scroll direction validation tests."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenact


class ScrollValidationTests(unittest.TestCase):
    def test_invalid_direction_is_refused_without_wheel_input(self):
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_wheel"
        ) as wheel:
            result = screenact.scroll("diagonal", amount=4)
        self.assertFalse(result.ok)
        self.assertIn("unsupported scroll direction", result.error)
        wheel.assert_not_called()

    def test_direction_is_normalised_before_scroll(self):
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_wheel"
        ) as wheel, patch.object(screenact.time, "sleep"):
            result = screenact.scroll(" RIGHT ", amount=2)
        self.assertTrue(result.ok)
        wheel.assert_called_once_with("right", 2)

    def test_scroll_amount_is_bounded(self):
        with patch.object(screenact, "available", return_value=(True, "")), patch.object(
            screenact, "_wheel"
        ) as wheel, patch.object(screenact.time, "sleep"):
            result = screenact.scroll("down", amount=1000)
        self.assertTrue(result.ok)
        wheel.assert_called_once_with("down", 20)


if __name__ == "__main__":
    unittest.main(verbosity=2)
