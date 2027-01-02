import unittest

from core import screenact


class ChromeForegroundMatchingTests(unittest.TestCase):
    def test_chrome_matches_google_chrome_taskbar_product_name(self):
        window = {
            "process": "ApplicationFrameHost.exe",
            "product": "Google Chrome",
            "title": "Inbox - Gmail",
        }
        self.assertEqual(screenact._taskbar_score("chrome", window), 3)

    def test_chrome_matches_its_executable_name(self):
        window = {
            "process": "chrome.exe",
            "product": "",
            "title": "YouTube",
        }
        self.assertEqual(screenact._taskbar_score("chrome", window), 3)

    def test_chrome_does_not_match_unrelated_browser_window(self):
        window = {
            "process": "firefox.exe",
            "product": "Mozilla Firefox",
            "title": "Chrome extensions help",
        }
        self.assertEqual(screenact._taskbar_score("chrome", window), 1)


if __name__ == "__main__":
    unittest.main()
