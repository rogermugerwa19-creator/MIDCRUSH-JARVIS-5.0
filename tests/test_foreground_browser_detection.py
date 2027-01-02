import unittest
from types import SimpleNamespace
from unittest.mock import patch

from actions import browser_control


class ForegroundBrowserDetectionTests(unittest.TestCase):
    def test_identifies_chrome_by_process_even_if_default_browser_is_edge(self):
        view = SimpleNamespace(app="chrome.exe", title="ChatGPT", pid=321)
        with patch("core.screenview.look", return_value=view), \
             patch("actions.browser_control._detect_default_browser",
                   side_effect=AssertionError("system default must not be used")):
            self.assertEqual(browser_control._detect_foreground_browser(), "chrome")

    def test_identifies_edge_by_process(self):
        self.assertEqual(browser_control._browser_from_window(
            "msedge.exe", "ChatGPT"), "edge")

    def test_uses_last_real_app_when_jarvis_is_foreground(self):
        view = SimpleNamespace(app="python.exe", title="JARVIS", pid=99)
        with patch("core.screenview.look", return_value=view), \
             patch("core.screenview.is_own_pid", return_value=True), \
             patch("core.screenview.front_windows", return_value=[
                 (100, "chrome.exe", "ChatGPT"),
                 (101, "msedge.exe", "Outlook"),
             ]):
            self.assertEqual(browser_control._detect_foreground_browser(), "chrome")

    def test_does_not_guess_default_when_no_browser_is_foreground(self):
        view = SimpleNamespace(app="notepad.exe", title="Notes", pid=44)
        with patch("core.screenview.look", return_value=view), \
             patch("actions.browser_control._detect_default_browser",
                   side_effect=AssertionError("must not guess")):
            self.assertIsNone(browser_control._detect_foreground_browser())

    def test_title_fallback_requires_browser_suffix(self):
        self.assertEqual(browser_control._browser_from_window(
            "ApplicationFrameHost.exe", "ChatGPT - Google Chrome"), "chrome")
        self.assertIsNone(browser_control._browser_from_window(
            "notepad.exe", "Notes about Chrome"))

    def test_native_action_uses_detected_foreground_chrome(self):
        with patch("core.screenact.focus_app",
                   return_value=SimpleNamespace(ok=True)), \
             patch("core.screenview.look",
                   return_value=SimpleNamespace(app="chrome.exe", title="Google Chrome", pid=321)), \
             patch("actions.computer_control.computer_control",
                   return_value="reload delivered") as desktop, \
             patch("actions.browser_control._detect_foreground_browser",
                   return_value="chrome"):
            result = browser_control._native_desktop_action(
                "reload", {}, None)
        self.assertEqual(result, "reload delivered")
        desktop.assert_called_once()
        self.assertEqual(desktop.call_args.kwargs["parameters"]["target_app"], "chrome")


if __name__ == "__main__":
    unittest.main()
