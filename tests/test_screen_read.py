import unittest
from types import SimpleNamespace
from unittest.mock import patch

from actions import computer_control


class ScreenReadTests(unittest.TestCase):
    def test_screen_read_returns_structured_untrusted_screen_content(self):
        view = SimpleNamespace(
            source="uia",
            reason="",
            to_model_block=lambda **kwargs: "<<<UNTRUSTED source=screen>>>SCREEN DATA<<<END UNTRUSTED>>>",
        )
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, None, None, "")):
            result = computer_control._screen_read(max_elements=80)

        self.assertIn("UNTRUSTED source=screen", result)
        self.assertIn("SCREEN DATA", result)

    def test_screen_read_reports_real_capture_failure(self):
        with patch.object(computer_control, "_screen_context",
                          return_value=(None, None, None, "Chrome could not be focused")):
            result = computer_control._screen_read(target_app="Chrome")

        self.assertIn("status=failed", result)
        self.assertIn("Chrome could not be focused", result)


if __name__ == "__main__":
    unittest.main()
