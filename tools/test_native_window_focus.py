"""Regression tests for native Windows window focusing in computer_control."""
import ctypes
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import computer_control


class _Proc:
    def __init__(self, fn):
        self.fn = fn
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        return self.fn(*args)


class _Api:
    def __init__(self, title="Chrome - YouTube", foreground=101, allow_focus=True):
        self.title = title
        self.foreground = foreground
        self.allow_focus = allow_focus
        self.EnumWindows = _Proc(self._enum_windows)
        self.IsWindowVisible = _Proc(lambda _hwnd: True)
        self.GetWindowTextLengthW = _Proc(lambda hwnd: len(self.title) if hwnd == 101 else 0)
        self.GetWindowTextW = _Proc(self._get_window_text)
        self.ShowWindow = _Proc(lambda _hwnd, _command: True)
        self.SetForegroundWindow = _Proc(lambda _hwnd: self.allow_focus)
        self.GetForegroundWindow = _Proc(lambda: self.foreground)

    def _enum_windows(self, callback, _):
        callback(101, 0)
        return True

    def _get_window_text(self, hwnd, buffer, _size):
        value = self.title if hwnd == 101 else "Other window"
        buffer.value = value
        return len(value)


class NativeWindowFocusTests(unittest.TestCase):
    def _run(self, api, title="youtube"):
        with patch.object(computer_control, "_get_os", return_value="windows"), \
             patch.object(ctypes, "WinDLL", return_value=api, create=True), \
             patch.object(ctypes, "WINFUNCTYPE", side_effect=lambda *_: (lambda fn: fn), create=True), \
             patch.object(computer_control.time, "sleep"), \
             patch.object(computer_control.subprocess, "run") as subprocess_run:
            result = computer_control._focus_window(title)
        subprocess_run.assert_not_called()
        return result

    def test_title_match_is_case_insensitive_substring(self):
        self.assertTrue(computer_control._window_title_matches("Chrome - YouTube", "youtube"))
        self.assertFalse(computer_control._window_title_matches("Chrome", "Firefox"))

    def test_focus_success_requires_foreground_readback(self):
        result = self._run(_Api(foreground=101))
        self.assertIn("status=done", result)
        self.assertIn("detail=", result)
        self.assertIn("Focused and verified window", result)

    def test_no_matching_window_reports_failure(self):
        result = self._run(_Api(title=""), "Firefox")
        self.assertIn("no visible window matched", result)

    def test_windows_foreground_lock_refusal_reports_failure(self):
        result = self._run(_Api(foreground=101, allow_focus=False))
        self.assertIn("refused to focus", result)

    def test_focus_is_not_claimed_when_foreground_readback_differs(self):
        result = self._run(_Api(foreground=202))
        self.assertIn("focus was not verified", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
