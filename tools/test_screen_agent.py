"""Regression tests for the accessibility-first screen agent.

These tests use synthetic accessibility elements only. They never move the
mouse, type into a real application, take screenshots, or contact Gemini.
Run with: python tools/test_screen_agent.py
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import screen_agent, screenview


def element(eid, name, role=screenview.ROLE_BUTTON, enabled=True, protected=False, focused=False):
    return screenview.Element(
        eid=eid,
        role=role,
        name=name,
        value="",
        left=20 + eid * 10,
        top=30,
        width=120,
        height=32,
        enabled=enabled,
        focused=focused,
        protected=protected,
    )


def view(elements):
    return screenview.View(
        os_name="windows",
        source="uia",
        degraded=False,
        app="test-app",
        title="Test Window",
        pid=123,
        bounds=(0, 0, 1920, 1080),
        window_rect=(0, 0, 900, 700),
        elements=elements,
        windows=[("test-app", "Test Window")],
        digest="before",
        stable_digest="stable",
    )


class FindElementTests(unittest.TestCase):
    def test_unique_exact_match_is_selected(self):
        current = view([
            element(0, "New Post"),
            element(1, "Posts"),
        ])
        found, error, _ = screen_agent.find_element("New Post", current)
        self.assertEqual(error, "")
        self.assertEqual(found.label, "New Post")

    def test_unique_partial_match_is_selected(self):
        current = view([element(0, "Search")])
        found, error, _ = screen_agent.find_element("search bar", current)
        self.assertEqual(error, "")
        self.assertEqual(found.label, "Search")

    def test_duplicate_exact_matches_are_not_guessed(self):
        current = view([
            element(0, "New Post"),
            element(1, "New Post"),
        ])
        found, error, _ = screen_agent.find_element("New Post", current)
        self.assertIsNone(found)
        self.assertIn("Several controls", error)

    def test_generic_field_suffix_matches_accessible_title_name(self):
        current = view([
            element(0, "Title", role=screenview.ROLE_EDIT),
            element(1, "Body", role=screenview.ROLE_EDIT),
        ])
        found, error, _ = screen_agent.find_element(
            "title field", current, roles=(screenview.ROLE_EDIT,)
        )
        self.assertEqual(error, "")
        self.assertEqual(found.label, "Title")

    def test_contextual_title_field_matches_unique_title_control(self):
        current = view([
            element(0, "Title", role=screenview.ROLE_EDIT),
            element(1, "Body", role=screenview.ROLE_EDIT),
        ])
        found, error, _ = screen_agent.find_element(
            "post title input", current, roles=(screenview.ROLE_EDIT,)
        )
        self.assertEqual(error, "")
        self.assertEqual(found.label, "Title")

    def test_generic_field_suffix_does_not_choose_between_duplicate_titles(self):
        current = view([
            element(0, "Title", role=screenview.ROLE_EDIT),
            element(1, "Title", role=screenview.ROLE_EDIT),
        ])
        found, error, _ = screen_agent.find_element(
            "title field", current, roles=(screenview.ROLE_EDIT,)
        )
        self.assertIsNone(found)
        self.assertIn("Several controls", error)

    def test_chrome_new_tab_duplicate_uses_tab_strip_visual_target(self):
        from core import screenact
        first = screenview.Element(
            eid=0, role=screenview.ROLE_BUTTON, name="New tab", value="",
            left=320, top=30, width=28, height=28,
        )
        second = screenview.Element(
            eid=1, role=screenview.ROLE_BUTTON, name="New tab", value="",
            left=520, top=420, width=120, height=40,
        )
        current = screenview.View(
            os_name="windows", source="uia", degraded=False,
            app="chrome.exe", title="New tab - Google Chrome", pid=123,
            bounds=(0, 0, 1920, 1080), window_rect=(100, 50, 1200, 800),
            elements=[first, second],
        )
        point = screenact.Point(334, 64, origin="vision", label="Chrome tab-strip New tab button")
        with patch.object(screen_agent, "_vision_point", return_value=point) as vision:
            target, found_view, source, error = screen_agent.find_target("New tab", view=current)

        self.assertIs(target, point)
        self.assertIs(found_view, current)
        self.assertEqual(source, "vision")
        self.assertEqual(error, "")
        self.assertIn("top tab strip", vision.call_args.args[0])

    def test_non_chrome_duplicate_new_tab_stays_ambiguous(self):
        current = view([
            element(0, "New tab"),
            element(1, "New tab"),
        ])
        target, _, _, error = screen_agent.find_target("New tab", view=current)
        self.assertIsNone(target)
        self.assertIn("Several controls", error)

    def test_weak_single_substring_is_not_selected(self):
        current = view([element(0, "New")])
        found, error, _ = screen_agent.find_element("New Post", current)
        self.assertIsNone(found)
        self.assertIn("closely enough", error)

    def test_truncated_accessibility_label_is_accepted_when_strong_prefix(self):
        current = view([element(0, "Document")])
        found, error, _ = screen_agent.find_element("Documents", current)
        self.assertEqual(error, "")
        self.assertEqual(found.label, "Document")

    def test_disabled_controls_are_not_candidates(self):
        current = view([element(0, "Submit", enabled=False)])
        found, error, _ = screen_agent.find_element("Submit", current)
        self.assertIsNone(found)
        self.assertIn("No matching", error)

    def test_role_filter_restricts_to_text_fields(self):
        current = view([
            element(0, "Search", role=screenview.ROLE_BUTTON),
            element(1, "Search", role=screenview.ROLE_EDIT),
        ])
        found, error, _ = screen_agent.find_element(
            "Search", current, roles=(screenview.ROLE_EDIT,)
        )
        self.assertEqual(error, "")
        self.assertEqual(found.role, screenview.ROLE_EDIT)

    def test_empty_description_is_rejected(self):
        current = view([element(0, "Search")])
        found, error, _ = screen_agent.find_element("  ", current)
        self.assertIsNone(found)
        self.assertIn("No element description", error)


class ActionSafetyTests(unittest.TestCase):
    def test_vision_point_on_assistant_window_is_refused_before_input(self):
        from core import screenact
        point = screenact.Point(400, 300, origin="vision", label="Close")
        with patch.object(screenact, "_on_screen", return_value=True), patch.object(
            screenact, "_lands_on_self", return_value=True
        ):
            resolved, refusal = screenact._resolve(point, "click")
        self.assertIsNone(resolved)
        self.assertIsNotNone(refusal)
        self.assertIn("assistant's own window", refusal.error)

    def test_accessibility_element_on_assistant_window_is_refused(self):
        from core import screenact
        target = element(0, "Close")
        with patch.object(screenact, "_on_screen", return_value=True), patch.object(
            screenact, "_lands_on_self", return_value=True
        ):
            resolved, refusal = screenact._resolve(target, "click")
        self.assertIsNone(resolved)
        self.assertIsNotNone(refusal)
        self.assertIn("assistant's own window", refusal.error)

    def test_ambiguous_click_asks_instead_of_choosing(self):
        current = view([
            element(0, "Delete"),
            element(1, "Delete"),
        ])
        with patch.object(
            screen_agent, "find_target",
            return_value=(None, current, "", "Several controls match 'Delete'. Ask which one."),
        ):
            result = screen_agent.screen_click("Delete")
        self.assertIn("status=ask", result)
        self.assertIn("NOTHING was done", result)

    def test_click_refuses_if_foreground_changes_after_target_lookup(self):
        from core import screenact
        current = view([element(0, "New Post")])
        with patch.object(
            screen_agent, "find_target",
            return_value=(current.elements[0], current, "accessibility", ""),
        ), patch.object(
            screen_agent.screenview, "_foreground",
            return_value=("other-app.exe", "Other Window", 456, 2),
        ), patch.object(screenact, "click") as click:
            result = screen_agent.screen_click("New Post")
        self.assertIn("status=failed", result)
        self.assertIn("Focus changed", result)
        click.assert_not_called()

    def test_type_refuses_if_foreground_changes_after_target_lookup(self):
        from core import screenact
        field = element(0, "Search", role=screenview.ROLE_EDIT)
        current = view([field])
        with patch.object(
            screen_agent, "find_target",
            return_value=(field, current, "accessibility", ""),
        ), patch.object(screen_agent, "look", return_value=current), patch.object(
            screen_agent.screenview, "_foreground",
            return_value=("other-app.exe", "Other Window", 456, 2),
        ), patch.object(screenact, "type_text") as type_text:
            result = screen_agent.screen_type("Search", "test query")
        self.assertIn("status=failed", result)
        self.assertIn("Focus changed", result)
        type_text.assert_not_called()

    def test_screen_type_can_focus_target_app_and_types_without_clearing_by_default(self):
        from types import SimpleNamespace
        from core import screenact
        field = element(0, "Search", role=screenview.ROLE_EDIT)
        current = view([field])
        delivered = SimpleNamespace(ok=True, error="")
        with patch.object(screenact, "focus_app", return_value=delivered) as focus, \
             patch.object(screen_agent, "look", return_value=current), \
             patch.object(screen_agent, "find_target",
                          return_value=(field, current, "accessibility", "")) as find, \
             patch.object(screen_agent, "_foreground_matches", return_value=(True, "")), \
             patch.object(screenact, "type_text", return_value=delivered) as type_text, \
             patch.object(screenact, "field_text", return_value="new query"), \
             patch.object(screenact, "text_landed", return_value=True):
            result = screen_agent.screen_type(
                "Search", "new query", target_app="test-app"
            )
        focus.assert_called_once_with("test-app")
        find.assert_called_once_with(
            "Search", view=current, allow_vision=False,
            roles=(screenview.ROLE_EDIT, screenview.ROLE_COMBOBOX),
        )
        type_text.assert_called_once_with("new query", target=field, clear_first=False)
        self.assertIn("status=done", result)

    def test_screen_type_supports_only_the_os_focused_named_rich_text_surface(self):
        from types import SimpleNamespace
        from core import screenact
        editor = element(0, "Document", role=screenview.ROLE_TEXT, focused=True)
        current = view([editor])
        delivered = SimpleNamespace(ok=True, error="")
        with patch.object(screen_agent, "look", return_value=current), \
             patch.object(screen_agent, "find_target",
                          return_value=(None, current, "", "No accessible text field matched.")), \
             patch.object(screen_agent, "_foreground_matches", return_value=(True, "")), \
             patch.object(screenact, "type_text", return_value=delivered) as type_text, \
             patch.object(screenact, "field_text", return_value=None):
            result = screen_agent.screen_type("Document", "A new paragraph")
        type_text.assert_called_once_with(
            "A new paragraph", target=None, clear_first=False
        )
        self.assertIn("status=unverified", result)
        self.assertIn("typed", result)

    def test_screen_type_refuses_clear_first_on_rich_text_document(self):
        from core import screenact
        editor = element(0, "Document", role=screenview.ROLE_TEXT, focused=True)
        current = view([editor])
        with patch.object(screen_agent, "look", return_value=current), \
             patch.object(screen_agent, "find_target",
                          return_value=(None, current, "", "No accessible text field matched.")), \
             patch.object(screen_agent, "_foreground_matches", return_value=(True, "")), \
             patch.object(screenact, "type_text") as type_text:
            result = screen_agent.screen_type(
                "Document", "replacement", clear_first=True
            )
        self.assertIn("status=failed", result)
        self.assertIn("No text was sent", result)
        type_text.assert_not_called()

    def test_screen_type_refuses_unfocused_document_surface(self):
        from core import screenact
        editor = element(0, "Document", role=screenview.ROLE_TEXT)
        current = view([editor])
        with patch.object(screen_agent, "look", return_value=current), \
             patch.object(screen_agent, "find_target",
                          return_value=(None, current, "", "No accessible text field matched.")), \
             patch.object(screenact, "type_text") as type_text:
            result = screen_agent.screen_type("Document", "Do not type")
        self.assertIn("status=failed", result)
        self.assertIn("Focus the intended editor first", result)
        type_text.assert_not_called()

    def test_screen_type_never_uses_vision_fallback(self):
        current = view([])
        with patch.object(screen_agent, "look", return_value=current), patch.object(
            screen_agent, "find_target",
            return_value=(None, current, "", "No accessible text field matched."),
        ) as find:
            result = screen_agent.screen_type("Password", "example")
        self.assertFalse(find.call_args.kwargs["allow_vision"])
        self.assertIn("status=failed", result)
        self.assertIn("NOT happen", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)