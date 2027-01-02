"""Native browser control must diagnose failures and never use an extension bridge."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import browser_control


class NativeBrowserRecoveryTests(unittest.TestCase):
    def test_failed_click_runs_native_diagnostics_then_fresh_single_retry(self):
        first = "status=failed action=screen_click reason=target_not_found"
        second = "status=done action=screen_click verified=true"
        with patch.object(browser_control, "_native_desktop_action",
                          side_effect=[first, second]) as native, \
             patch("actions.diagnostics.diagnostics",
                   return_value="Native browser windows inspected") as debug:
            result = browser_control._native_browser_action_with_debug(
                "smart_click", {"description": "New Post"}, "chrome"
            )
        self.assertIn("status=done", result)
        self.assertEqual(native.call_count, 2)
        debug.assert_called_once_with({"mode": "browser_debug"}, player=None)

    def test_unverified_click_is_diagnosed_but_never_repeated(self):
        unverified = (
            "status=unverified action=screen_click input_delivered=true "
            "reason=screen_did_not_change"
        )
        with patch.object(browser_control, "_native_desktop_action",
                          return_value=unverified) as native, \
             patch("actions.diagnostics.diagnostics",
                   return_value="Native-only browser report"):
            result = browser_control._native_browser_action_with_debug(
                "smart_click", {"description": "Continue"}, "chrome"
            )
        self.assertIn("Native-only browser report", result)
        native.assert_called_once()

    def test_failed_typing_is_diagnosed_without_retyping(self):
        failed = "status=failed action=screen_type reason=field_not_found"
        with patch.object(browser_control, "_native_desktop_action",
                          return_value=failed) as native, \
             patch("actions.diagnostics.diagnostics",
                   return_value="Native-only browser report"):
            result = browser_control._native_browser_action_with_debug(
                "smart_type", {"description": "Search", "text": "query"}, "chrome"
            )
        self.assertIn("Native-only browser report", result)
        native.assert_called_once()

    def test_extension_bridge_entrypoint_is_removed(self):
        self.assertFalse(hasattr(browser_control, "_browser_bridge_action"))

    def test_existing_browser_action_uses_native_controller(self):
        with patch.object(browser_control._registry, "has", return_value=False), \
             patch.object(browser_control, "_native_browser_action_with_debug",
                          return_value="status=done action=screen_click verified=true") as native:
            result = browser_control.browser_control(
                {"action": "smart_click", "browser": "chrome",
                 "description": "New tab"}, player=None
            )
        self.assertIn("status=done", result)
        native.assert_called_once()


if __name__ == "__main__":
    unittest.main()
