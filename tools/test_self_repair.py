"""Tests for JERVIS self-troubleshooting safety and behaviour."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import self_repair


class SelfRepairTests(unittest.TestCase):
    def test_diagnose_runs_only_bounded_selected_regression_suite(self):
        completed = type("Completed", (), {
            "returncode": 0, "stdout": "Ran 20 tests\nOK", "stderr": ""
        })()
        with patch.object(self_repair.subprocess, "run", return_value=completed) as run:
            result = self_repair.self_repair({"mode": "diagnose"})

        self.assertIn("SELF-DIAGNOSIS: PASS", result)
        self.assertEqual(run.call_args.args[0][1:3], ["-m", "unittest"])
        self.assertEqual(run.call_args.kwargs["cwd"], str(self_repair.ROOT))
        self.assertEqual(run.call_args.kwargs["timeout"], self_repair._TEST_TIMEOUT_SECONDS)
        self.assertEqual(run.call_args.kwargs["env"]["PYTHONDONTWRITEBYTECODE"], "1")

    def test_failed_diagnosis_reports_failure_and_does_not_repair(self):
        completed = type("Completed", (), {
            "returncode": 1, "stdout": "FAILED (failures=1)", "stderr": ""
        })()
        with patch.object(self_repair.subprocess, "run", return_value=completed), \
             patch("actions.dev_agent._start_improve") as repair:
            result = self_repair.self_repair({"mode": "diagnose"})

        self.assertIn("SELF-DIAGNOSIS: FAIL", result)
        self.assertIn("No source files", result)
        repair.assert_not_called()

    def test_repair_requires_explicit_confirmation(self):
        with patch("actions.dev_agent._start_improve") as repair:
            result = self_repair.self_repair({"mode": "repair"})

        self.assertIn("status=ask", result)
        repair.assert_not_called()

    def test_confirmed_repair_uses_existing_backup_and_test_protected_coding_agent(self):
        with patch("actions.dev_agent._start_improve",
                   return_value="[STARTED]") as repair:
            result = self_repair.self_repair({
                "mode": "repair", "confirm_repair": True,
            })

        self.assertEqual(result, "[STARTED]")
        self.assertEqual(repair.call_args.args[0], str(self_repair.ROOT))
        instruction = repair.call_args.args[1]
        self.assertIn("Do not edit credentials", instruction)
        self.assertIn("run relevant regression tests", instruction)

    def test_screen_mode_delegates_to_existing_permission_gated_diagnostics(self):
        with patch("actions.diagnostics.diagnostics",
                   return_value="[CONFIRMATION_PENDING]") as diag:
            result = self_repair.self_repair({
                "mode": "screen", "target_app": "Chrome",
            })

        self.assertEqual(result, "[CONFIRMATION_PENDING]")
        self.assertEqual(diag.call_args.args[0],
                         {"mode": "screen", "target_app": "Chrome"})

    def test_unknown_mode_is_rejected(self):
        result = self_repair.self_repair({"mode": "repair_everything"})
        self.assertIn("status=failed", result)


if __name__ == "__main__":
    unittest.main()
