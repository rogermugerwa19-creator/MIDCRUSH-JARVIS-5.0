"""Public computer_control actions are checked against the shared screen layer."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import computer_control, diagnostics as diagnostics_action
from core import screenact, screenview


def ok(action="test"):
    return SimpleNamespace(ok=True, action=action, warnings=[], error="")


class ComputerControlScreenactTests(unittest.TestCase):
    def setUp(self):
        # Keep these actuator/dispatch tests focused on their implementation.
        # Permission-manager behavior is covered by tools/test_computer_use.py.
        self._permission_bypass = patch(
            "core.computer_use.with_app_permission",
            side_effect=lambda **kwargs: kwargs["run"](),
        )
        self._permission_bypass.start()

    def tearDown(self):
        self._permission_bypass.stop()

    def test_screen_find_reports_ambiguous_controls_instead_of_first_hit(self):
        from core import screen_agent
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, screenact, screenview, "")), \
             patch.object(screen_agent, "find_element",
                          return_value=(None, "Several controls exactly match 'Search'.", view)):
            result = computer_control._screen_find("Search")
        self.assertIn("AMBIGUOUS", result)
        self.assertIn("No control was selected", result)

    def test_named_screen_click_refuses_ambiguous_controls(self):
        from core import screen_agent
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, screenact, screenview, "")), \
             patch.object(screen_agent, "find_target",
                          return_value=(None, view, "", "Several controls exactly match 'Publish'.")), \
             patch.object(screenact, "click") as click:
            result = computer_control._screen_click("Publish")
        self.assertIn("status=ask", result)
        click.assert_not_called()

    def test_named_screen_click_refuses_if_foreground_changed(self):
        from core import screen_agent
        target = SimpleNamespace(name="New Post", value="", role="button", eid=2, rect=(10, 10, 80, 30))
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, screenact, screenview, "")), \
             patch.object(screen_agent, "find_target",
                          return_value=(target, view, "accessibility", "")), \
             patch.object(screen_agent, "_foreground_matches",
                          return_value=(False, "Focus changed to another application.")), \
             patch.object(screenact, "click") as click:
            result = computer_control._screen_click("New Post")
        self.assertIn("status=failed", result)
        self.assertIn("Focus changed", result)
        click.assert_not_called()

    def test_named_screen_click_recovers_when_hud_steals_focus(self):
        from core import screen_agent
        target = SimpleNamespace(name="Address bar", value="", role="edit", eid=7, rect=(80, 40, 700, 32))
        view = SimpleNamespace(app="chrome.exe", pid=123, title="New tab - Google Chrome")
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, screenact, screenview, "")), \
             patch.object(screen_agent, "find_target",
                          return_value=(target, view, "accessibility", "")), \
             patch.object(screen_agent, "_foreground_matches",
                          side_effect=[(False, "Focus changed to pythonw.exe."), (True, "")]), \
             patch.object(computer_control, "_restore_target_focus_after_hud",
                          return_value=True) as restore, \
             patch.object(screenact, "click", return_value=ok("click")) as click, \
             patch.object(screenview, "wait_stable", return_value=SimpleNamespace()), \
             patch.object(screenview, "changed", return_value=True):
            result = computer_control._screen_click("Address bar", "Chrome")
        restore.assert_called_once_with(view, screenact, screenview)
        click.assert_called_once_with(
            target, button="left", clicks=1, expect_process="chrome.exe"
        )
        self.assertIn("status=done", result)

    def test_named_screen_click_can_use_a_verified_vision_target(self):
        from core import screen_agent
        point = screenact.Point(250, 180, origin="vision", label="Canvas toolbar button")
        view = SimpleNamespace(app="paint.exe", pid=123, title="Paint")
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, screenact, screenview, "")), \
             patch.object(screen_agent, "find_target",
                          return_value=(point, view, "vision", "")) as find, \
             patch.object(screen_agent, "_foreground_matches",
                          return_value=(True, "")), \
             patch.object(screenact, "click", return_value=ok("click")) as click, \
             patch.object(screenview, "wait_stable", return_value=SimpleNamespace()) as settle, \
             patch.object(screenview, "changed", return_value=True):
            result = computer_control._screen_click("Canvas toolbar button")
        find.assert_called_once_with(
            "Canvas toolbar button", view=view, allow_vision=True
        )
        click.assert_called_once_with(
            point, button="left", clicks=1, expect_process="paint.exe"
        )
        self.assertIn("status=done", result)

    def test_named_screen_click_uses_strict_match_and_process_guard(self):
        from core import screen_agent
        target = SimpleNamespace(name="New Post", value="", role="button", eid=2, rect=(10, 10, 80, 30))
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(computer_control, "_screen_context",
                          return_value=(view, screenact, screenview, "")), \
             patch.object(screen_agent, "find_target",
                          return_value=(target, view, "accessibility", "")) as match, \
             patch.object(screen_agent, "_foreground_matches",
                          return_value=(True, "")), \
             patch.object(screenact, "click", return_value=ok("click")) as click, \
             patch.object(screenview, "wait_stable", return_value=SimpleNamespace()) as settle, \
             patch.object(screenview, "changed", return_value=True):
            result = computer_control._screen_click("New Post")
        match.assert_called_once_with("New Post", view=view, allow_vision=True)
        click.assert_called_once_with(
            target, button="left", clicks=1, expect_process="chrome.exe"
        )
        self.assertIn("status=done", result)

    def test_named_click_alias_dispatches_by_description(self):
        with patch.object(computer_control, "_screen_click", return_value="clicked") as click:
            result = computer_control._computer_control_impl({
                "action": "click", "description": "New Post",
                "target_app": "Chrome",
            })
        self.assertEqual(result, "clicked")
        click.assert_called_once_with("New Post", "Chrome", "left", 1)

    def test_named_double_click_alias_dispatches_by_description(self):
        with patch.object(computer_control, "_screen_click", return_value="double clicked") as click:
            result = computer_control._computer_control_impl({
                "action": "double_click", "description": "Downloads",
                "target_app": "File Explorer",
            })
        self.assertEqual(result, "double clicked")
        click.assert_called_once_with("Downloads", "File Explorer", "left", 2)

    def test_named_right_click_alias_dispatches_by_description(self):
        with patch.object(computer_control, "_screen_click", return_value="context menu") as click:
            result = computer_control._computer_control_impl({
                "action": "right_click", "description": "Project folder",
                "target_app": "File Explorer",
            })
        self.assertEqual(result, "context menu")
        click.assert_called_once_with("Project folder", "File Explorer", "right", 1)

    def test_named_click_alias_still_confirms_publish(self):
        with patch.object(
            computer_control, "_request_action_confirmation",
            return_value="confirmation pending",
        ) as gate, patch.object(computer_control, "_screen_click") as click:
            result = computer_control._computer_control_impl({
                "action": "click", "description": "Publish",
                "target_app": "Chrome",
            })
        self.assertEqual(result, "confirmation pending")
        click.assert_not_called()
        self.assertIn("Publish", gate.call_args.kwargs["detail"])

    def test_click_without_coordinates_or_description_fails_without_actuation(self):
        with patch.object(computer_control, "_safe_coordinate_click") as click:
            result = computer_control._computer_control_impl({"action": "click"})
        self.assertIn("status=failed", result)
        click.assert_not_called()

    def test_named_screen_double_click_dispatches_to_verified_target(self):
        with patch.object(computer_control, "_screen_click", return_value="double clicked") as click:
            result = computer_control._computer_control_impl({
                "action": "screen_double_click",
                "description": "Downloads",
                "target_app": "File Explorer",
            })
        self.assertEqual(result, "double clicked")
        click.assert_called_once_with("Downloads", "File Explorer", "left", 2)

    def test_named_screen_right_click_dispatches_to_verified_target(self):
        with patch.object(computer_control, "_screen_click", return_value="context menu") as click:
            result = computer_control._computer_control_impl({
                "action": "screen_right_click",
                "description": "Project folder",
                "target_app": "File Explorer",
            })
        self.assertEqual(result, "context menu")
        click.assert_called_once_with("Project folder", "File Explorer", "right", 1)

    def test_named_double_and_right_click_require_app_permission(self):
        from core import computer_use
        for action in ("screen_double_click", "screen_right_click"):
            with self.subTest(action=action):
                self.assertIn(action, computer_use.DESKTOP_ACTIONS)
                with patch(
                    "core.computer_use.with_app_permission",
                    return_value="permission checked",
                ) as gate:
                    result = computer_control.computer_control({
                        "action": action, "description": "Downloads",
                        "target_app": "File Explorer",
                    })
                self.assertEqual(result, "permission checked")
                self.assertEqual(gate.call_args.kwargs["action"], action)

    def test_screen_type_dispatches_named_field_typing_without_clearing_by_default(self):
        with patch("core.screen_agent.screen_type", return_value="typed") as type_field:
            result = computer_control._computer_control_impl({
                "action": "screen_type",
                "description": "Search",
                "text": "Central City",
                "target_app": "Chrome",
            })
        self.assertEqual(result, "typed")
        type_field.assert_called_once_with(
            description="Search",
            text="Central City",
            clear_first=False,
            target_app="Chrome",
        )

    def test_screen_type_is_app_permission_gated(self):
        from core import computer_use
        self.assertIn("screen_type", computer_use.DESKTOP_ACTIONS)
        with patch(
            "core.computer_use.with_app_permission",
            return_value="permission checked",
        ) as gate:
            result = computer_control.computer_control({
                "action": "screen_type",
                "description": "Search",
                "text": "hello",
                "target_app": "Chrome",
            })
        self.assertEqual(result, "permission checked")
        self.assertEqual(gate.call_args.kwargs["action"], "screen_type")
        self.assertEqual(gate.call_args.kwargs["target_app"], "Chrome")

    def test_public_entrypoint_routes_desktop_actions_through_permission_manager(self):
        with patch(
            "core.computer_use.with_app_permission",
            return_value="permission checked",
        ) as gate:
            result = computer_control.computer_control(
                {"action": "click", "x": 20, "y": 30, "target_app": "Chrome"}
            )
        self.assertEqual(result, "permission checked")
        self.assertEqual(gate.call_args.kwargs["action"], "click")
        self.assertEqual(gate.call_args.kwargs["target_app"], "Chrome")
        self.assertTrue(callable(gate.call_args.kwargs["run"]))
    def test_type_uses_unicode_screenact_typing_only_after_field_identification(self):
        with patch.object(computer_control, "_focused_editable", return_value=(None, "")), patch.object(
            computer_control, "_screen_state", return_value=None
        ), patch.object(screenact, "field_text", return_value=None), patch.object(
            computer_control, "_actuator_report", return_value="unverified"
        ), patch.object(screenact, "type_text", return_value=ok("type")) as send:
            result = computer_control._type("Hello 世界")
        send.assert_called_once_with("Hello 世界", target=None)
        self.assertIn("status=unverified", result)

    def test_smart_type_does_not_clear_when_no_editable_field_is_identified(self):
        with patch.object(computer_control, "_focused_editable", return_value=(None, "no field")) as identify, patch.object(
            screenact, "type_text"
        ) as send:
            result = computer_control._smart_type("replace me", clear_first=True)
        identify.assert_called_once()
        send.assert_not_called()
        self.assertIn("no field", result)

    def test_smart_type_clears_only_the_identified_focused_field(self):
        field = object()
        with patch.object(computer_control, "_focused_editable", return_value=(field, "")), patch.object(
            computer_control, "_screen_state", return_value=None
        ), patch.object(screenact, "field_text", return_value=None), patch.object(
            computer_control, "_actuator_report", return_value="unverified"
        ), patch.object(screenact, "type_text", return_value=ok("type")) as send:
            result = computer_control._smart_type("replacement", clear_first=True)
        send.assert_called_once_with("replacement", target=field, clear_first=True)
        self.assertIn("status=unverified", result)

    def test_clipboard_paste_uses_the_safe_type_path(self):
        with patch.object(computer_control, "_type", return_value="pasted") as send:
            result = computer_control._clipboard_paste("Luganda – café 世界")
        send.assert_called_once_with("Luganda – café 世界")
        self.assertEqual(result, "pasted")

    def test_clear_field_refuses_when_no_text_field_is_focused(self):
        with patch.object(computer_control, "_focused_editable", return_value=(None, "no field")), patch.object(
            screenact, "type_text"
        ) as send:
            result = computer_control._clear_field()
        send.assert_not_called()
        self.assertIn("no field", result)

    def test_clear_field_targets_only_the_identified_focused_edit_field(self):
        field = object()
        with patch.object(computer_control, "_focused_editable", return_value=(field, "")), patch.object(
            computer_control, "_screen_state", return_value=None
        ), patch.object(computer_control, "_actuator_report", return_value="unverified"), patch.object(
            screenact, "type_text", return_value=ok("type")
        ) as send:
            result = computer_control._clear_field()
        send.assert_called_once_with("", target=field, clear_first=True)
        self.assertEqual(result, "unverified")

    def test_tool_schema_declares_drag_coordinates_duration_and_repeat_count(self):
        properties = computer_control.TOOL["parameters"]["properties"]
        for key in ("x1", "y1", "x2", "y2", "duration", "presses"):
            self.assertIn(key, properties)

    def test_drag_refuses_missing_coordinates_instead_of_using_origin(self):
        with patch.object(computer_control, "_drag") as drag:
            result = computer_control.computer_control({
                "action": "drag", "x1": 1, "y1": 2, "x2": 30,
            })
        drag.assert_not_called()
        self.assertIn("y2", result)

    def test_drag_dispatch_passes_requested_duration(self):
        with patch.object(computer_control, "_drag", return_value="dragged") as drag:
            result = computer_control.computer_control({
                "action": "drag", "x1": 1, "y1": 2, "x2": 30, "y2": 40,
                "duration": 0.8,
            })
        self.assertEqual(result, "dragged")
        self.assertEqual(drag.call_args.args, (1, 2, 30, 40))
        self.assertEqual(drag.call_args.kwargs, {"duration": 0.8})

    def test_drag_duration_is_capped_before_actuation(self):
        with patch.object(screenact, "drag", return_value=ok("drag")) as drag, patch.object(
            computer_control, "_run_actuator", side_effect=lambda operation, callback: callback()
        ):
            computer_control._drag(1, 2, 30, 40, duration=1000)
        self.assertEqual(drag.call_args.kwargs, {"duration": 3.0})

    def test_move_without_coordinates_uses_relative_cursor_motion(self):
        with patch.object(computer_control, "_require_pyautogui"), patch.object(
            computer_control, "_move_relative", return_value="relative movement"
        ) as move:
            result = computer_control.computer_control({"action": "move", "x": 50})
        move.assert_called_once_with("up_down", 100)
        self.assertEqual(result, "relative movement")

    def test_drag_dispatch_uses_release_safe_screenact_path(self):
        with patch.object(screenact, "drag", return_value=ok("drag")) as drag, patch.object(
            computer_control, "_run_actuator", side_effect=lambda operation, callback: callback()
        ):
            computer_control._drag(1, 2, 30, 40, duration=0.7)
        start, end = drag.call_args.args
        self.assertEqual((start.x, start.y), (1, 2))
        self.assertEqual((end.x, end.y), (30, 40))
        self.assertEqual(drag.call_args.kwargs, {"duration": 0.7})

    def test_click_uses_guarded_coordinate_target(self):
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(screenact, "click", return_value=ok("click")) as click, patch.object(
            computer_control, "_guard_active_desktop", return_value=(view, "")
        ), patch("core.screen_agent._foreground_matches", return_value=(True, "")):
            computer_control._click(120, 240, "right", 2)
        target = click.call_args.args[0]
        self.assertIsInstance(target, screenact.Point)
        self.assertEqual((target.x, target.y), (120, 240))
        self.assertEqual(click.call_args.kwargs, {
            "button": "right", "clicks": 2, "expect_process": "chrome.exe"
        })

    def test_coordinate_click_refuses_when_active_app_cannot_be_verified(self):
        with patch.object(screenact, "click") as click, patch.object(
            computer_control, "_guard_active_desktop",
            return_value=(None, "Focus could not be verified."),
        ):
            result = computer_control._safe_coordinate_click(120, 240)
        self.assertIn("status=failed", result)
        self.assertIn("Focus could not be verified", result)
        click.assert_not_called()

    def test_actuator_refuses_when_foreground_changes_before_keyboard_input(self):
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(computer_control, "_guard_active_desktop", return_value=(view, "")), patch(
            "core.screen_agent._foreground_matches",
            side_effect=[(False, "Focus changed to another application.")],
        ), patch.object(computer_control, "_screen_state", return_value=view):
            callback = unittest.mock.Mock(return_value=ok("press"))
            result = computer_control._run_actuator("hotkey", callback)
        self.assertIn("status=failed", result)
        self.assertIn("Focus changed", result)
        callback.assert_not_called()

    def test_hotkey_uses_shared_chord_dispatch(self):
        with patch.object(screenact, "press", return_value=ok("press")) as press, patch.object(
            computer_control, "_run_actuator", side_effect=lambda operation, callback: callback()
        ):
            computer_control._hotkey("ctrl", "shift", "n")
        press.assert_called_once_with("ctrl+shift+n")

    def test_press_uses_shared_keyboard_dispatch(self):
        with patch.object(screenact, "press", return_value=ok("press")) as press, patch.object(
            computer_control, "_run_actuator", side_effect=lambda operation, callback, **kwargs: callback()
        ):
            computer_control._press("page down")
        press.assert_called_once_with("page down", presses=1)

    def test_press_action_exposes_repeat_count(self):
        with patch.object(screenact, "press", return_value=ok("press")) as press, patch.object(
            computer_control, "_run_actuator", side_effect=lambda operation, callback, **kwargs: callback()
        ):
            result = computer_control.computer_control({
                "action": "press", "key": "tab", "presses": 4,
            })
        press.assert_called_once_with("tab", presses=4)
        self.assertIn("presses", computer_control.TOOL["parameters"]["properties"])
        self.assertTrue(result)

    def test_scroll_uses_platform_correct_wheel(self):
        with patch.object(screenact, "scroll", return_value=ok("scroll")) as scroll, patch.object(
            computer_control, "_run_actuator", side_effect=lambda operation, callback: callback()
        ):
            computer_control._scroll("right", 5)
        scroll.assert_called_once_with("right", 5)

    def test_move_uses_verified_visible_pointer_glide(self):
        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        with patch.object(computer_control, "_guard_active_desktop",
                          return_value=(view, "")), \
             patch("core.screen_agent._foreground_matches", return_value=(True, "")), \
             patch.object(screenact, "move_pointer", return_value=ok("move")) as move:
            result = computer_control._move(20, 30)
        target = move.call_args.args[0]
        self.assertEqual((target.x, target.y), (20, 30))
        self.assertGreater(move.call_args.kwargs["duration"], 0)
        self.assertIn("status=done", result)

    def test_coordinate_mouse_movement_refuses_if_focus_cannot_be_verified(self):
        with patch.object(computer_control, "_guard_active_desktop",
                          return_value=(None, "Focus cannot be verified.")), \
             patch.object(screenact, "move_pointer") as move:
            result = computer_control._move(20, 30)
        self.assertIn("Focus cannot be verified", result)
        move.assert_not_called()


    def test_focus_verification_checks_actual_foreground_not_filtered_external_stack(self):
        # front_windows() excludes JERVIS. Chrome being first in that list
        # does not mean Chrome owns the real foreground while JERVIS is active.
        with patch("core.screenview._foreground",
                   return_value=("python.exe", "JERVIS HUD", 999, 1)), \
             patch("core.screenview.is_own_pid", return_value=True), \
             patch("core.screenview.front_windows",
                   return_value=[(123, "chrome.exe", "New Tab - Google Chrome")]):
            self.assertFalse(screenact._came_forward("Chrome"))

    def test_focus_verification_accepts_chrome_only_when_os_foreground_is_chrome(self):
        with patch("core.screenview._foreground",
                   return_value=("chrome.exe", "New Tab - Google Chrome", 123, 2)), \
             patch("core.screenview.is_own_pid", return_value=False):
            self.assertTrue(screenact._came_forward("Chrome"))

    def test_keyboard_focus_is_handed_back_before_hotkeys(self):
        with patch.object(screenact, "_self_has_keyboard", side_effect=[True, False]), patch.object(
            screenact, "step_aside", return_value=True
        ) as handoff:
            self.assertTrue(screenact.ensure_external_focus())
        handoff.assert_called_once_with()

    def test_keyboard_focus_handoff_fails_closed_if_previous_app_cannot_be_focused(self):
        with patch.object(screenact, "_self_has_keyboard", return_value=True), patch.object(
            screenact, "step_aside", return_value=False
        ):
            self.assertFalse(screenact.ensure_external_focus())

    def test_focused_editable_does_not_read_or_type_into_jarvis_window(self):
        with patch.object(screenact, "ensure_external_focus", return_value=False), patch(
            "core.screenview.look"
        ) as look:
            field, error = computer_control._focused_editable()
        self.assertIsNone(field)
        self.assertIn("No text or shortcut was sent", error)
        look.assert_not_called()

    def test_hover_is_allowed_over_assistant_window(self):
        point = screenact.Point(120, 140, origin="user", label="compact JARVIS window")
        with patch.object(screenact, "_on_screen", return_value=True), patch.object(
            screenact, "_lands_on_self", return_value=True
        ):
            resolved, refusal = screenact._resolve(point, "hover")
        self.assertIsNone(refusal)
        self.assertEqual(resolved, point)

    def test_click_remains_blocked_over_assistant_window(self):
        point = screenact.Point(120, 140, origin="user", label="compact JARVIS window")
        with patch.object(screenact, "_on_screen", return_value=True), patch.object(
            screenact, "_lands_on_self", return_value=True
        ):
            resolved, refusal = screenact._resolve(point, "click")
        self.assertIsNone(resolved)
        self.assertIsNotNone(refusal)
        self.assertIn("own window", refusal.error)


    def test_relative_up_down_moves_from_live_cursor_and_returns(self):
        class FakeMouse:
            def position(self):
                return (500, 400)

        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        moves = []
        with patch.object(computer_control, "_require_pyautogui"), \
             patch.object(computer_control, "pyautogui", FakeMouse()), \
             patch.object(screenview, "virtual_rect",
                          return_value={"left": 0, "top": 0,
                                        "width": 1200, "height": 900}), \
             patch.object(computer_control, "_guard_active_desktop",
                          return_value=(view, "")), \
             patch("core.screen_agent._foreground_matches", return_value=(True, "")), \
             patch.object(
                 screenact, "move_pointer",
                 side_effect=lambda point, duration=0.24, expect_process=None: (
                     moves.append((point.x, point.y)) or ok("move")
                 ),
             ):
            result = computer_control._move_relative("up and down", 80)
        self.assertEqual(moves, [
            (500, 320), (500, 480), (500, 400),
        ])
        self.assertIn("status=done", result)

    def test_relative_mouse_movement_stops_if_focus_changes(self):
        class FakeMouse:
            def position(self):
                return (500, 400)

        view = SimpleNamespace(app="chrome.exe", pid=123, title="Chrome")
        moves = []
        with patch.object(computer_control, "_require_pyautogui"), \
             patch.object(computer_control, "pyautogui", FakeMouse()), \
             patch.object(screenview, "virtual_rect",
                          return_value={"left": 0, "top": 0,
                                        "width": 1200, "height": 900}), \
             patch.object(computer_control, "_guard_active_desktop",
                          return_value=(view, "")), \
             patch("core.screen_agent._foreground_matches",
                   side_effect=[(True, ""), (False, "Foreground changed.")]), \
             patch.object(screenact, "move_pointer",
                          side_effect=lambda *a, **k: (moves.append(a[0]) or ok("move"))):
            result = computer_control._move_relative("up_down", 80)
        self.assertIn("Foreground changed", result)
        self.assertEqual(len(moves), 1)

    def test_diagnose_routes_to_native_app_diagnostics(self):
        with patch("actions.diagnostics.diagnostics",
                   return_value="deep screen report") as diagnose:
            result = computer_control.computer_control(
                {"action": "diagnose"}, player=object()
            )
        diagnose.assert_called_once()
        self.assertEqual(diagnose.call_args.args[0], {"mode": "app_debug", "target_app": ""})
        self.assertEqual(result, "deep screen report")


    def test_browser_diagnostics_identifies_visible_chrome_error(self):
        from types import SimpleNamespace
        view = SimpleNamespace(
            app="chrome.exe", title="Google Chrome", pid=123,
            source="uia", degraded=False, scan_ms=75.0,
            window_rect=(0, 0, 1200, 800), bounds=(0, 0, 1200, 800),
            reason="", windows=[("chrome.exe", "Google Chrome")],
            elements=[
                SimpleNamespace(role="text", name="This site can't be reached",
                                 value="", focused=False, protected=False),
            ],
        )
        with patch("core.computer_use._resolve_app",
                   return_value=("chrome", "Chrome", "chrome.exe")), \
             patch("core.computer_use.with_app_permission",
                   side_effect=lambda **kwargs: kwargs["run"]()), \
             patch("core.screenview.front_windows",
                   return_value=[(123, "chrome.exe", "Google Chrome")]), \
             patch("core.screenview.look", return_value=view), \
             patch.object(diagnostics_action, "_process_details",
                          return_value=["process details ok"]), \
             patch.object(diagnostics_action, "_browser_event_log_report",
                          return_value=["Browser crash history: clean"]):
            result = diagnostics_action.diagnostics({"mode": "browser"})
        self.assertIn("Visible browser error indicators", result)
        self.assertIn("err_name_not_resolved", result) if "err_name_not_resolved" in result else self.assertIn("this site can't be reached", result)

    def test_close_app_waits_for_ui_confirmation(self):
        with patch.object(
            computer_control, "_request_action_confirmation",
            return_value="confirmation pending",
        ) as gate, patch.object(computer_control, "_close_app") as close_app:
            result = computer_control.computer_control(
                {"action": "close_app", "app_name": "Chrome"}, player=object()
            )
        self.assertEqual(result, "confirmation pending")
        close_app.assert_not_called()
        run = gate.call_args.kwargs["run"]
        with patch.object(computer_control, "_close_app", return_value="closed") as close_app:
            self.assertEqual(run(), "closed")
            close_app.assert_called_once_with("Chrome", confirmed_index=None)

    def test_screen_click_of_publish_button_waits_for_ui_confirmation(self):
        with patch.object(
            computer_control, "_request_action_confirmation",
            return_value="confirmation pending",
        ) as gate, patch.object(computer_control, "_screen_click") as click:
            result = computer_control.computer_control(
                {"action": "screen_click", "description": "Publish"}
            )
        self.assertEqual(result, "confirmation pending")
        click.assert_not_called()
        self.assertIn("Publish", gate.call_args.kwargs["detail"])

    def test_coordinate_click_on_delete_control_waits_for_confirmation(self):
        with patch.object(computer_control, "_coordinate_target_label",
                          return_value="Delete"), \
             patch.object(computer_control, "_request_action_confirmation",
                          return_value="confirmation pending") as gate, \
             patch.object(computer_control, "_safe_coordinate_click") as click:
            result = computer_control.computer_control(
                {"action": "click", "x": 100, "y": 100}
            )
        self.assertEqual(result, "confirmation pending")
        click.assert_not_called()
        self.assertIn("Delete", gate.call_args.kwargs["detail"])


    def test_typing_verification_uses_actual_focused_field_readback(self):
        with patch.object(screenact, "field_text", return_value="Hello 世界 from JERVIS") as readback:
            result = computer_control._verify_typed_text("type", "Hello 世界")
        readback.assert_called_once_with()
        self.assertIn("status=done", result)
        self.assertIn("focused field text read-back", result)

    def test_typing_verification_refuses_to_claim_success_when_text_is_absent(self):
        with patch.object(screenact, "field_text", return_value="different search"):
            result = computer_control._verify_typed_text("type", "Central City")
        self.assertIn("status=unverified", result)
        self.assertIn("before retrying", result)

    def test_clear_first_typing_requires_exact_field_contents(self):
        with patch.object(screenact, "field_text", return_value="prefix replacement suffix"):
            result = computer_control._verify_typed_text(
                "smart_type", "replacement", clear_first=True
            )
        self.assertIn("status=unverified", result)

    def test_clear_first_empty_text_is_verified_only_when_field_is_empty(self):
        with patch.object(screenact, "field_text", return_value=""):
            result = computer_control._verify_typed_text(
                "smart_type", "", clear_first=True
            )
        self.assertIn("status=done", result)

    def test_unavailable_field_readback_stays_unverified_without_screen_fallback(self):
        with patch.object(screenact, "field_text", return_value=None), patch.object(
            computer_control, "_actuator_report"
        ) as report:
            result = computer_control._verify_typed_text("type", "Hello")
        self.assertIn("status=unverified", result)
        report.assert_not_called()

    def test_field_readback_mismatch_never_retries_or_resends_text(self):
        with patch.object(screenact, "field_text", return_value="unchanged") as readback, patch.object(
            screenact, "type_text"
        ) as send:
            result = computer_control._verify_typed_text("type", "new value")
        self.assertIn("status=unverified", result)
        readback.assert_called_once_with()
        send.assert_not_called()


    def test_named_click_verification_detects_target_focus_change(self):
        before_target = SimpleNamespace(role="button", name="Open", value="",
                                        enabled=True, focused=False,
                                        checked=None, selected=None)
        after_target = SimpleNamespace(role="button", name="Open", value="",
                                        enabled=True, focused=True,
                                        checked=None, selected=None)
        before = SimpleNamespace(title="App", elements=[before_target],
                                 stable_digest="same", digest="before")
        after = SimpleNamespace(title="App", elements=[after_target],
                                stable_digest="same", digest="after",
                                degraded=False)
        with patch.object(screenview, "changed", return_value=True):
            self.assertTrue(computer_control._click_effect_observed(
                before, after, before_target, screenview
            ))

    def test_named_click_verification_detects_checkbox_state_change(self):
        before_target = SimpleNamespace(role="checkbox", name="Enable option",
                                        value="", enabled=True, focused=False,
                                        checked=False, selected=None)
        after_target = SimpleNamespace(role="checkbox", name="Enable option",
                                       value="", enabled=True, focused=False,
                                       checked=True, selected=None)
        before = SimpleNamespace(title="App", elements=[before_target],
                                 stable_digest="same", digest="before")
        after = SimpleNamespace(title="App", elements=[after_target],
                                stable_digest="same", digest="after",
                                degraded=False)
        with patch.object(screenview, "changed", return_value=True):
            self.assertTrue(computer_control._click_effect_observed(
                before, after, before_target, screenview
            ))

    def test_named_click_does_not_claim_success_for_unrelated_content_change(self):
        target = SimpleNamespace(role="button", name="Open", value="",
                                 enabled=True, focused=False,
                                 checked=None, selected=None)
        before = SimpleNamespace(title="App", elements=[target],
                                 stable_digest="controls", digest="before")
        after = SimpleNamespace(title="App", elements=[target],
                                stable_digest="controls", digest="after",
                                degraded=False)
        with patch.object(screenview, "changed", return_value=True):
            self.assertFalse(computer_control._click_effect_observed(
                before, after, target, screenview
            ))

    def test_named_click_verification_accepts_control_disappearing_from_complete_tree(self):
        target = SimpleNamespace(role="button", name="Open", value="",
                                 enabled=True, focused=False,
                                 checked=None, selected=None)
        before = SimpleNamespace(title="App", elements=[target],
                                 stable_digest="before", digest="before")
        after = SimpleNamespace(title="App", elements=[],
                                stable_digest="after", digest="after",
                                degraded=False)
        with patch.object(screenview, "changed", return_value=True):
            self.assertTrue(computer_control._click_effect_observed(
                before, after, target, screenview
            ))

    def test_named_click_verification_rejects_degraded_empty_tree(self):
        target = SimpleNamespace(role="button", name="Open", value="",
                                 enabled=True, focused=False,
                                 checked=None, selected=None)
        before = SimpleNamespace(title="App", elements=[target],
                                 stable_digest="before", digest="before")
        after = SimpleNamespace(title="App", elements=[],
                                stable_digest="after", digest="after",
                                degraded=True)
        with patch.object(screenview, "changed", return_value=True):
            self.assertFalse(computer_control._click_effect_observed(
                before, after, target, screenview
            ))

    def test_vision_click_verification_uses_live_screen_change(self):
        point = screenact.Point(40, 50, origin="vision", label="Canvas button")
        before = SimpleNamespace(digest="before")
        after = SimpleNamespace(digest="after")
        with patch.object(screenview, "changed", return_value=True):
            self.assertTrue(computer_control._click_effect_observed(
                before, after, point, screenview
            ))

    def test_tab_reports_done_only_when_focused_control_changes(self):
        old = SimpleNamespace(
            role="edit", name="Search", rect=(10, 10, 200, 30),
            focused=True,
        )
        new = SimpleNamespace(
            role="button", name="Submit", rect=(10, 50, 80, 30),
            focused=True,
        )
        before = SimpleNamespace(
            pid=123, app="chrome.exe", degraded=False, elements=[old],
        )
        after = SimpleNamespace(
            pid=123, app="chrome.exe", degraded=False, elements=[new],
        )
        with patch.object(screenview, "look", return_value=after):
            result = computer_control._actuator_report(
                "press", ok("press"), before, verification_key="tab"
            )
        self.assertIn("status=done", result)
        self.assertIn("focused control changed", result)

    def test_tab_with_unreadable_or_unchanged_focus_stays_unverified(self):
        old = SimpleNamespace(
            role="edit", name="Search", rect=(10, 10, 200, 30),
            focused=True,
        )
        before = SimpleNamespace(
            pid=123, app="chrome.exe", degraded=False, elements=[old],
        )
        after = SimpleNamespace(
            pid=123, app="chrome.exe", degraded=True, elements=[],
        )
        with patch.object(screenview, "look", return_value=after):
            result = computer_control._actuator_report(
                "press", ok("press"), before, verification_key="tab"
            )
        self.assertIn("status=unverified", result)

    def test_tab_focus_change_in_another_application_is_not_success(self):
        old = SimpleNamespace(
            role="edit", name="Search", rect=(10, 10, 200, 30),
            focused=True,
        )
        new = SimpleNamespace(
            role="button", name="Submit", rect=(10, 50, 80, 30),
            focused=True,
        )
        before = SimpleNamespace(
            pid=123, app="chrome.exe", degraded=False, elements=[old],
        )
        after = SimpleNamespace(
            pid=456, app="notepad.exe", degraded=False, elements=[new],
        )
        with patch.object(screenview, "look", return_value=after), patch.object(
            screenview, "changed", return_value=True
        ):
            result = computer_control._actuator_report(
                "press", ok("press"), before, verification_key="tab"
            )
        self.assertIn("status=unverified", result)


    def test_failed_action_queues_diagnostics_without_running_them_inline(self):
        from core import computer_use
        failure = "status=unverified operation=click"
        with patch.object(computer_control, "_computer_control_impl", return_value=failure) as impl, patch.object(computer_use, "_resolve_app", return_value=("chrome", "Chrome", "chrome.exe")), patch.object(computer_control, "_queue_app_diagnostics", return_value="queued job_id=DBG-0001") as queued, patch("actions.diagnostics._diagnostics_unchecked") as diagnose:
            result = computer_control._run_with_app_diagnostics(
                {"action": "click", "target_app": "chrome.exe"},
                approved_app="chrome.exe",
            )
        self.assertIn("queued job_id=DBG-0001", result)
        queued.assert_called_once_with("chrome.exe", player=None)
        diagnose.assert_not_called()
        impl.assert_called_once()

    def test_background_diagnostic_queue_starts_one_daemon_worker(self):
        class FakeQueue:
            def __init__(self):
                self.items = []
            def full(self):
                return False
            def put_nowait(self, item):
                self.items.append(item)

        fake_queue = FakeQueue()
        with patch.object(computer_control, "_DEBUG_QUEUE", fake_queue), patch.object(computer_control, "_DEBUG_THREAD", None), patch.object(computer_control, "_DEBUG_JOBS", {}), patch.object(computer_control, "_DEBUG_SEQUENCE", 0), patch("actions.computer_control.threading.Thread") as thread:
            thread.return_value.start = lambda: None
            result = computer_control._queue_app_diagnostics("chrome.exe")
        self.assertIn("job_id=DBG-0001", result)
        self.assertEqual(len(fake_queue.items), 1)
        self.assertEqual(fake_queue.items[0]["status"], "queued")
        thread.assert_called_once()
        self.assertTrue(thread.call_args.kwargs["daemon"])

    def test_duplicate_app_diagnostic_is_deduplicated(self):
        class FakeQueue:
            def full(self):
                return False
            def put_nowait(self, item):
                raise AssertionError("duplicate job must not be queued")

        jobs = {
            "DBG-0004": {
                "id": "DBG-0004", "app": "chrome.exe",
                "status": "running", "player": None,
            }
        }
        with patch.object(computer_control, "_DEBUG_QUEUE", FakeQueue()), patch.object(computer_control, "_DEBUG_JOBS", jobs):
            result = computer_control._queue_app_diagnostics("CHROME.EXE")
        self.assertIn("already running", result)
        self.assertIn("DBG-0004", result)

    def test_background_debug_status_returns_completed_report(self):
        jobs = {
            "DBG-0005": {
                "id": "DBG-0005", "app": "chrome.exe",
                "status": "done", "report": "UI Automation healthy",
            }
        }
        with patch.object(computer_control, "_DEBUG_JOBS", jobs):
            result = computer_control._background_debug_status("DBG-0005")
        self.assertIn("UI Automation healthy", result)
        self.assertIn("done", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
