import unittest
from types import SimpleNamespace
from unittest.mock import patch

from actions import computer_control
from core import screenview


class DesktopDiagnosticsTests(unittest.TestCase):
    def test_reports_foreground_accessibility_and_window_health(self):
        view = SimpleNamespace(
            os_name="windows",
            app="chrome.exe",
            title="ChatGPT - Google Chrome",
            pid=123,
            source="uia",
            degraded=False,
            reason="",
            elements=[
                SimpleNamespace(role="button", enabled=True, focused=False),
                SimpleNamespace(role="edit", enabled=True, focused=True),
                SimpleNamespace(role="text", enabled=True, focused=False),
            ],
            windows=[("chrome.exe", "ChatGPT - Google Chrome"),
                     ("notepad.exe", "Notes")],
        )
        with patch("core.screenview.look", return_value=view):
            result = computer_control._desktop_diagnostics()
        self.assertIn("foreground=chrome.exe", result)
        self.assertIn("screen_reader=uia", result)
        self.assertIn("controls=3", result)
        self.assertIn("actionable_controls=2", result)
        self.assertIn("focused_controls=1", result)
        self.assertIn("notepad.exe: Notes", result)

    def test_screenview_can_inspect_background_browser_without_focus_change(self):
        elements = [
            screenview.Element(
                eid=index, role=screenview.ROLE_BUTTON, name=f"Button {index}",
                value="", left=20 + index * 60, top=40, width=50, height=30,
            )
            for index in range(3)
        ]
        with patch.object(screenview, "_OS", "windows"), \
             patch.object(screenview, "_HAS_PYWINAUTO", True), \
             patch.object(screenview, "ensure_per_monitor_dpi"), \
             patch.object(screenview, "_physical_to_logical", return_value=1.0), \
             patch.object(screenview, "_logical_screen", return_value=(0, 0, 1600, 900)), \
             patch.object(screenview, "_foreground",
                          return_value=("python.exe", "JERVIS", 99, 111)), \
             patch.object(screenview, "_window_for_pid_windows",
                          return_value=(456, "My page - Google Chrome")) as locate, \
             patch.object(screenview, "all_windows", return_value=[
                 ("chrome.exe", "My page - Google Chrome")
             ]), \
             patch.object(screenview, "_foreground_rect",
                          return_value=(10, 10, 1200, 800)), \
             patch.object(screenview, "_is_own_window", return_value=False), \
             patch.object(screenview, "_is_slow", return_value=False), \
             patch.object(screenview, "_scan_windows", return_value=elements) as scan, \
             patch.dict("sys.modules", {
                 "psutil": SimpleNamespace(
                     Process=lambda _pid: SimpleNamespace(name=lambda: "chrome.exe")
                 )
             }):
            view = screenview.look(
                budget_s=1.0, allow_ocr=False,
                target_pid=123, target_title="My page - Google Chrome",
            )

        locate.assert_called_once_with(123, "My page - Google Chrome")
        self.assertEqual(scan.call_args.args[0], 456)
        self.assertEqual(view.app, "chrome.exe")
        self.assertEqual(view.title, "My page - Google Chrome")
        self.assertEqual(view.pid, 123)
        self.assertEqual(view.source, "uia")
        self.assertFalse(view.degraded)

    def test_reports_screen_reader_degradation_reason(self):
        view = SimpleNamespace(
            os_name="windows", app="notepad.exe", title="Notes", pid=456,
            source="none", degraded=True, reason="UI Automation timed out",
            elements=[], windows=[],
        )
        with patch("core.screenview.look", return_value=view):
            result = computer_control._desktop_diagnostics()
        self.assertIn("degraded=True", result)
        self.assertIn("UI Automation timed out", result)


if __name__ == "__main__":
    unittest.main()
