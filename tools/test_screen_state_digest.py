"""State-aware screen fingerprints prevent duplicate desktop actions."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screenview


def make_element(*, checked=None, selected=None, focused=False):
    return screenview.Element(
        eid=0, role=screenview.ROLE_CHECKBOX, name="Remember me",
        value="", left=10, top=10, width=100, height=24,
        checked=checked, selected=selected, focused=focused,
    )


class ScreenStateDigestTests(unittest.TestCase):
    def test_checked_change_is_visible_to_action_verification(self):
        before = screenview._digest_elements("app", "window", [make_element(checked=False)])
        after = screenview._digest_elements("app", "window", [make_element(checked=True)])
        self.assertNotEqual(before, after)

    def test_selected_change_is_visible_to_action_verification(self):
        before = screenview._digest_elements("app", "window", [make_element(selected=False)])
        after = screenview._digest_elements("app", "window", [make_element(selected=True)])
        self.assertNotEqual(before, after)

    def test_focus_change_is_visible_to_action_verification(self):
        before = screenview._digest_elements("app", "window", [make_element(focused=False)])
        after = screenview._digest_elements("app", "window", [make_element(focused=True)])
        self.assertNotEqual(before, after)

    def test_stable_digest_tracks_checked_and_selected_state(self):
        before = screenview._digest_stable("app", "window", [make_element(checked=False, selected=False)])
        checked = screenview._digest_stable("app", "window", [make_element(checked=True, selected=False)])
        selected = screenview._digest_stable("app", "window", [make_element(checked=False, selected=True)])
        self.assertNotEqual(before, checked)
        self.assertNotEqual(before, selected)

    def test_unknown_state_remains_distinct_from_false(self):
        unknown = screenview._digest_elements("app", "window", [make_element(checked=None)])
        unchecked = screenview._digest_elements("app", "window", [make_element(checked=False)])
        self.assertNotEqual(unknown, unchecked)

    def test_selected_state_is_exposed_to_screen_reader(self):
        item = screenview.Element(
            eid=1, role=screenview.ROLE_LISTITEM, name="Report.docx",
            value="", left=0, top=0, width=100, height=20, selected=True,
        )
        self.assertIs(screenview.Element.to_dict(item)["selected"], True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
