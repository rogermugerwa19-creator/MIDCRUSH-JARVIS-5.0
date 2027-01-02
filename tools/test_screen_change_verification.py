"""Screen-change verification must never infer success from missing evidence."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenview


def view(*, app="example.exe", pid=123, digest="before"):
    return SimpleNamespace(app=app, pid=pid, digest=digest)


class ScreenChangeVerificationTests(unittest.TestCase):
    def test_distinct_readable_snapshots_confirm_change_in_same_app(self):
        self.assertTrue(screenview.changed(view(digest="a"), view(digest="b")))

    def test_identical_snapshots_do_not_confirm_change(self):
        self.assertFalse(screenview.changed(view(digest="same"), view(digest="same")))

    def test_missing_before_snapshot_is_not_success_evidence(self):
        self.assertFalse(screenview.changed(None, view(digest="after")))

    def test_missing_after_snapshot_is_not_success_evidence(self):
        self.assertFalse(screenview.changed(view(digest="before"), None))

    def test_missing_fingerprint_is_not_success_evidence(self):
        self.assertFalse(screenview.changed(view(digest=""), view(digest="after")))
        self.assertFalse(screenview.changed(view(digest="before"), view(digest="")))

    def test_process_switch_is_ambiguous_not_a_verified_action(self):
        self.assertFalse(screenview.changed(
            view(app="example.exe", pid=123, digest="before"),
            view(app="example.exe", pid=456, digest="after"),
        ))

    def test_application_switch_is_ambiguous_not_a_verified_action(self):
        self.assertFalse(screenview.changed(
            view(app="example.exe", digest="before"),
            view(app="other.exe", digest="after"),
        ))


if __name__ == "__main__":
    unittest.main(verbosity=2)
