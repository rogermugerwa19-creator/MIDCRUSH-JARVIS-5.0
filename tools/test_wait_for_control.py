"""Tests for the non-mutating wait-for-control primitive."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import computer_control
from core import screen_agent, screenview


def make_view():
    return screenview.View(
        os_name="windows", source="uia", degraded=False,
        app="chrome.exe", title="Example", pid=123,
        elements=[], windows=[("chrome.exe", "Example")],
    )


def make_element():
    return screenview.Element(
        eid=1, role=screenview.ROLE_BUTTON, name="Continue",
        value="", left=10, top=10, width=100, height=30,
    )


class WaitForControlTests(unittest.TestCase):
    def test_returns_verified_when_control_appears(self):
        current = make_view()
        target = make_element()
        with patch.object(computer_control, "_screen_context",
                          return_value=(current, None, None, "")), \
             patch.object(screen_agent, "find_element",
                          return_value=(target, "", current)):
            result = computer_control._wait_for_screen_element("Continue", timeout=1)
        self.assertIn("status=done", result)
        self.assertIn("verified=true", result)
        self.assertIn("Continue", result)

    def test_ambiguous_control_stops_and_asks(self):
        current = make_view()
        with patch.object(computer_control, "_screen_context",
                          return_value=(current, None, None, "")), \
             patch.object(screen_agent, "find_element",
                          return_value=(None, "Several controls match Continue.", current)):
            result = computer_control._wait_for_screen_element("Continue", timeout=1)
        self.assertIn("status=ask", result)
        self.assertIn("Several controls", result)

    def test_timeout_is_unverified_and_sends_no_input(self):
        current = make_view()
        with patch.object(computer_control, "_screen_context",
                          return_value=(current, None, None, "")), \
             patch.object(screen_agent, "find_element",
                          return_value=(None, "not visible", current)), \
             patch.object(computer_control.time, "monotonic", side_effect=[0.0, 1.0]), \
             patch.object(computer_control.time, "sleep") as sleep:
            result = computer_control._wait_for_screen_element("Continue", timeout=0.5)
        self.assertIn("status=unverified", result)
        self.assertIn("No input was sent", result)
        sleep.assert_not_called()

    def test_empty_description_fails_without_screen_access(self):
        with patch.object(computer_control, "_screen_context") as inspect:
            result = computer_control._wait_for_screen_element(" ")
        self.assertIn("status=failed", result)
        inspect.assert_not_called()

    def test_timeout_is_capped(self):
        current = make_view()
        with patch.object(computer_control, "_screen_context",
                          return_value=(current, None, None, "")), \
             patch.object(screen_agent, "find_element",
                          return_value=(None, "not visible", current)), \
             patch.object(computer_control.time, "monotonic", side_effect=[0.0, 31.0]), \
             patch.object(computer_control.time, "sleep"):
            result = computer_control._wait_for_screen_element("Continue", timeout=300)
        self.assertIn("30.0s", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
