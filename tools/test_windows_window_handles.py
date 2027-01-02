"""Windows-only regression tests for pointer-sized HWND handling."""
import ctypes
import unittest
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ctypes import wintypes
from unittest.mock import MagicMock, patch

from core import screenact, screenview


class WindowsWindowHandleTests(unittest.TestCase):
    def setUp(self):
        if screenview._OS != "windows":
            self.skipTest("Windows API regression test")

    def _fake_user32(self, hwnd):
        api = MagicMock()
        api.GetForegroundWindow.return_value = hwnd
        api.GetWindowTextLengthW.return_value = 4
        api.GetWindowTextW.side_effect = lambda _hwnd, buf, _size: setattr(buf, "value", "Test") or 4

        def set_pid(_hwnd, pointer):
            ctypes.cast(pointer, ctypes.POINTER(wintypes.DWORD)).contents.value = 4321
            return 1

        api.GetWindowThreadProcessId.side_effect = set_pid
        api.IsWindowVisible.return_value = True

        def enumerate_windows(callback, _param):
            callback(hwnd, 0)
            return True

        api.EnumWindows.side_effect = enumerate_windows
        return api


    def test_input_thread_sets_dpi_awareness_before_pointer_move(self):
        from core.screenact import Point

        events = []

        def mark_dpi():
            events.append("dpi")

        def mark_move(*_args, **_kwargs):
            events.append("move")

        fake_mouse = SimpleNamespace(
            FAILSAFE_POINTS=[],
            moveTo=MagicMock(side_effect=mark_move),
            position=MagicMock(return_value=(100, 200)),
        )
        with patch.object(screenact, "_OS", "windows"), \
             patch.object(screenact, "pyautogui", fake_mouse), \
             patch.object(screenview, "ensure_per_monitor_dpi", side_effect=mark_dpi) as ensure, \
             patch.object(screenact, "_notify_cursor"), \
             patch.object(screenact, "HOVER_S", 0):
            screenact._move_to(Point(100, 200, origin="element"))

        ensure.assert_called_once_with()
        self.assertIn("move", events)
        self.assertLess(events.index("dpi"), events.index("move"))

    def test_foreground_window_preserves_64_bit_handle(self):
        hwnd = 0x123456789ABC
        api = self._fake_user32(hwnd)
        with patch.object(ctypes, "WinDLL", return_value=api, create=True):
            _name, title, pid, handle = screenview._foreground_windows()
        self.assertEqual(title, "Test")
        self.assertEqual(pid, 4321)
        self.assertEqual(handle, hwnd)

    def test_window_enumeration_callback_preserves_64_bit_handle(self):
        hwnd = 0x123456789ABC
        api = self._fake_user32(hwnd)
        with patch.object(ctypes, "WinDLL", return_value=api, create=True):
            found = screenview._all_windows_windows()
        self.assertEqual(found, [("", "Test")])
        api.EnumWindows.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
