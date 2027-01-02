"""Source-level regression checks for the compact orb's animation/audio bridge."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def class_node(path: str, class_name: str):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    return next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )


def method_node(cls, method_name: str):
    return next(
        node for node in cls.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == method_name
    )


class MiniOrbBridgeTests(unittest.TestCase):
    def test_audio_callback_has_a_real_main_window_bridge(self):
        main = class_node("gui/window.py", "MainWindow")
        method = method_node(main, "set_audio_level")
        calls = [
            node for node in ast.walk(method)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "emit"
        ]
        self.assertTrue(calls, "audio callback must emit a Qt signal")
        self.assertTrue(any(
            isinstance(node.func.value, ast.Attribute)
            and node.func.value.attr == "_orb_audio_sig"
            for node in calls
        ), "audio callback must update the compact orb signal")

    def test_main_window_connects_audio_signal_to_orb(self):
        main = class_node("gui/window.py", "MainWindow")
        init = method_node(main, "__init__")
        source = ast.unparse(init)
        self.assertIn("_orb_audio_sig.connect(self._compact_window.set_audio_level)", source)

    def test_compact_orb_keeps_particle_and_speech_animation(self):
        orb = class_node("gui/overlays.py", "CompactAssistantWindow")
        init = ast.unparse(method_node(orb, "__init__"))
        animate = ast.unparse(method_node(orb, "_animate_glow"))
        paint = ast.unparse(method_node(orb, "paintEvent"))
        self.assertIn("_glow_timer.start()", init)
        self.assertIn("self.update()", animate)
        self.assertIn("drawEllipse", paint)
        self.assertIn("drawRoundedRect", paint)
        self.assertIn("_audio_level", paint)

    def test_permission_banner_restores_hud_when_mini_orb_is_active(self):
        main = class_node("gui/window.py", "MainWindow")
        method = ast.unparse(method_node(main, "_show_confirm_banner"))
        self.assertIn("if not self.isVisible()", method)
        self.assertIn("self._leave_compact_mode()", method)

    def test_relative_mouse_prompt_explains_coordinate_free_up_down(self):
        source = (ROOT / "actions/computer_control.py").read_text(encoding="utf-8")
        self.assertIn("direction='up_down'", source)
        self.assertIn("x/y are not required", source)
        start = source.index("def _move_relative(")
        end = source.index("\n\ndef _drag(", start)
        method = source[start:end]
        self.assertIn("_guard_active_desktop", method)
        self.assertIn("_foreground_matches", method)


if __name__ == "__main__":
    unittest.main()
