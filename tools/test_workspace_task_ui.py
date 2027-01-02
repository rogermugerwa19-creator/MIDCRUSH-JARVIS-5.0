"""Workspace UI tests for honest background-task scope and visible progress."""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def source_class(path: str, name: str):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    return next(node for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == name)


def source_method(cls, name: str) -> str:
    node = next(node for node in cls.body
                if isinstance(node, ast.FunctionDef) and node.name == name)
    return ast.unparse(node)


class WorkspaceTaskUiTests(unittest.TestCase):
    def test_workspace_explains_background_research_and_active_desktop_scope(self):
        workspace = source_class("gui/overlays.py", "WorkspaceOverlay")
        init = source_method(workspace, "__init__")
        self.assertIn("Background jobs are durable research and report tasks", init)
        self.assertIn("visible Windows desktop", init)
        self.assertIn("Computer and desktop task (active session)", init)

    def test_workspace_task_rows_show_round_progress_and_recent_work(self):
        workspace = source_class("gui/overlays.py", "WorkspaceOverlay")
        refresh = source_method(workspace, "_refresh_background_tasks")
        self.assertIn("QProgressBar()", refresh)
        self.assertIn("latest_progress", refresh)
        self.assertIn("rounds_done", refresh)
        self.assertIn("rounds_total", refresh)

    def test_background_workspace_tasks_are_research_only(self):
        source = (ROOT / "core/tasks/desktop.py").read_text(encoding="utf-8")
        self.assertIn("durable research-only Workspace task", source)
        self.assertIn('agent="researcher"', source)
        self.assertIn('origin="workspace"', source)




    def test_screen_watch_status_omits_protected_controls(self):
        from actions import computer_control
        from unittest.mock import patch
        snapshot = {
            "captured_at": 1_800_000_000.0,
            "app": "chrome.exe",
            "title": "Google Chrome",
            "pid": 321,
            "source": "uia",
            "degraded": False,
            "controls": [
                {"role": "button", "name": "New tab", "enabled": True},
            ],
        }
        with patch.object(computer_control, "_SCREEN_WATCH_THREAD",
                          type("Thread", (), {"is_alive": lambda self: True})()), \
             patch.object(computer_control, "_SCREEN_WATCH_STOP") as stop, \
             patch.object(computer_control, "_SCREEN_WATCH_SNAPSHOT", snapshot), \
             patch.object(computer_control, "_SCREEN_WATCH_ERROR", ""):
            stop.is_set.return_value = False
            result = computer_control.screen_watch_status()
        self.assertIn("chrome.exe", result)
        self.assertIn("New tab", result)
        self.assertIn("does not transmit snapshots on its own", result)

class StartupBriefingWakeModeTests(unittest.TestCase):

    def test_morning_brief_off_still_keeps_startup_greeting_enabled(self):
        import tempfile
        from core.routines.desktop import seed_defaults
        from core.routines.engine import RoutineEngine

        host = type("Host", (), {
            "ready": lambda self: True,
            "idle_seconds": lambda self: 0,
            "builtin": lambda self, name, options: None,
            "log": lambda self, message: None,
        })()
        with tempfile.TemporaryDirectory() as directory:
            engine = RoutineEngine(
                Path(directory) / "routines.json", host,
                autostart=False,
            )
            seed_defaults(engine, brief_enabled=False)
            opening = engine.find_builtin("briefing")
        self.assertIsNotNone(opening)
        self.assertTrue(opening["enabled"])
        self.assertFalse(opening["options"]["news"])


    def test_morning_brief_toggle_changes_news_not_greeting_enablement(self):
        from unittest.mock import patch
        from core.routines import desktop
        updates = []
        fake_engine = type("Engine", (), {
            "find_builtin": lambda self, name: {"id": "briefing-1", "enabled": True},
            "update": lambda self, rid, **fields: updates.append((rid, fields)),
        })()
        with patch.object(desktop, "_engine", fake_engine), patch(
            "memory.config_manager.save_brief_enabled"
        ):
            desktop.mirror_brief_switch(False)
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][0], "briefing-1")
        self.assertTrue(updates[0][1]["enabled"])
        self.assertFalse(updates[0][1]["options"]["news"])

    def test_startup_briefing_runs_when_wake_word_mode_starts_asleep(self):
        import tempfile
        from core.routines.engine import RoutineEngine

        calls = []
        host = type("Host", (), {
            "ready": lambda self: True,
            "idle_seconds": lambda self: 0,
            "builtin": lambda self, name, options: calls.append((name, options)),
            "log": lambda self, message: None,
        })()
        with tempfile.TemporaryDirectory() as directory:
            engine = RoutineEngine(
                Path(directory) / "routines.json", host,
                clock=lambda: 1_800_000_000.0,
                mono=lambda: 100.0,
                autostart=False,
            )
            engine.add(
                name="Opening briefing", kind="builtin", builtin="briefing",
                trigger={"type": "startup"}, system=True, enabled=True,
                options={"news": False},
            )
            engine.session_started(awake=False)
            engine.tick()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "briefing")
        self.assertEqual(calls[0][1], {"news": False})


if __name__ == "__main__":
    unittest.main(verbosity=2)
