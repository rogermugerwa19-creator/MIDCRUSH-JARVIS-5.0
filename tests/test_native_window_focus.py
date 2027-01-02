import unittest

from actions.computer_control import _window_title_matches


class WindowTitleMatchingTests(unittest.TestCase):
    def test_matches_case_insensitive_subtitle(self):
        self.assertTrue(_window_title_matches("YouTube - Google Chrome", "youtube"))

    def test_rejects_unrelated_window(self):
        self.assertFalse(_window_title_matches("Notepad", "Chrome"))

    def test_rejects_empty_title_or_query(self):
        self.assertFalse(_window_title_matches("", "Chrome"))
        self.assertFalse(_window_title_matches("Chrome", ""))


if __name__ == "__main__":
    unittest.main()
