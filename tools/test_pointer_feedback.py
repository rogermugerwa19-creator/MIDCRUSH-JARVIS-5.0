"""Tests for the optional, thread-safe GUI pointer-feedback bridge."""
import unittest
import sys
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import pointer_feedback


class PointerFeedbackTests(unittest.TestCase):
    def tearDown(self):
        pointer_feedback.set_dispatcher(None)

    def test_notify_forwards_action_and_details(self):
        dispatch = Mock()
        pointer_feedback.set_dispatcher(dispatch)
        pointer_feedback.notify("target", x=120, y=240, label="Search")
        dispatch.assert_called_once_with(
            "target", {"x": 120, "y": 240, "label": "Search"}
        )

    def test_screenact_mouse_feedback_uses_same_cursor_observer(self):
        from core import screenact
        observed = []
        screenact.set_cursor_observer(lambda x, y, active: observed.append((x, y, active)))
        try:
            screenact._notify_cursor(321, 654)
        finally:
            screenact.set_cursor_observer(None)
        self.assertEqual(observed, [(321, 654, True)])

    def test_drag_loop_publishes_intermediate_pointer_positions(self):
        from core import screenact
        import inspect
        source = inspect.getsource(screenact.drag)
        self.assertIn("_notify_cursor(current_x, current_y)", source)
        self.assertIn("_notify_cursor(b.x, b.y)", source)

    def test_main_window_routes_accessibility_feedback_to_existing_cursor(self):
        import ast
        window_source = (ROOT / "gui" / "window.py").read_text(encoding="utf-8")
        tree = ast.parse(window_source)
        imported = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "gui.overlays"
            and any(alias.name == "ComputerCursorOverlay" for alias in node.names)
            for node in ast.walk(tree)
        )
        self.assertTrue(imported, "MainWindow must import the existing cursor overlay")
        self.assertIn("_pointer_feedback.set_dispatcher(_dispatch_pointer_feedback)", window_source)
        self.assertIn("self._cursor_position_sig.emit(int(x), int(y), True)", window_source)

    def test_cursor_overlay_has_distinct_native_ibeam_state(self):
        # Inspect source without importing the full GUI module (which pulls in
        # optional desktop packages such as psutil on minimal CI runners).
        source = (ROOT / "gui" / "overlays.py").read_text(encoding="utf-8")
        cursor_source = source.split("class ComputerCursorOverlay", 1)[1].split(
            "# ── Mark 58", 1
        )[0]
        self.assertIn("GetCursorInfo", cursor_source)
        self.assertIn("IDC_IBEAM", cursor_source)
        self.assertIn('self._cursor_kind == "ibeam"', cursor_source)
        self.assertIn("painter.drawLine(19, 7, 19, 45)", cursor_source)
        self.assertIn("WA_TransparentForMouseEvents", cursor_source)

    def test_notify_is_safe_when_window_is_not_registered(self):
        pointer_feedback.set_dispatcher(None)
        pointer_feedback.notify("clear")

    def test_notify_does_not_break_actions_when_window_is_closing(self):
        def closing(*_args):
            raise RuntimeError("wrapped C++ object has been deleted")
        pointer_feedback.set_dispatcher(closing)
        pointer_feedback.notify("click", x=1, y=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
