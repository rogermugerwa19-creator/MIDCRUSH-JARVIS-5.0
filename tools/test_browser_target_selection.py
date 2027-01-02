"""Regression tests for visible-control routing in the user's existing browser."""
import sys
import unittest
from unittest.mock import AsyncMock
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import browser_control


class FakeElement:
    def __init__(self, value="", visible=True, enabled=True):
        self.value = value
        self.visible = visible
        self.enabled = enabled
        self.clicks = 0
        self.fills = 0

    async def is_visible(self):
        return self.visible

    async def is_enabled(self):
        return self.enabled

    async def click(self, timeout=None):
        self.clicks += 1

    async def fill(self, value, timeout=None):
        self.fills += 1
        self.value = value

    async def input_value(self, timeout=None):
        return self.value

    async def text_content(self, timeout=None):
        return self.value


class FakeLocator:
    def __init__(self, elements=()):
        self.elements = list(elements)

    async def count(self):
        return len(self.elements)

    def nth(self, index):
        return self.elements[index]


class FakeBody:
    async def inner_text(self, timeout=None):
        return "page content"


class FakePage:
    def __init__(self, roles=None, placeholders=None, labels=None, selectors=None):
        self.roles = roles or {}
        self.placeholders = placeholders or {}
        self.labels = labels or {}
        self.selectors = selectors or {}
        self.url = "https://example.test/"

    def get_by_role(self, role, name=None):
        return self.roles.get((role, name), FakeLocator())

    def get_by_text(self, text, exact=False):
        return FakeLocator()

    def get_by_placeholder(self, text, exact=False):
        return self.placeholders.get(text, FakeLocator())

    def get_by_label(self, text, exact=False):
        return self.labels.get(text, FakeLocator())

    def locator(self, selector):
        return FakeBody() if selector == "body" else self.selectors.get(selector, FakeLocator())

    async def title(self):
        return "Example"

    async def wait_for_timeout(self, delay):
        return None





class ExistingBrowserRoutingTests(unittest.TestCase):
    def test_smart_click_uses_visible_label_through_shared_screen_agent(self):
        with patch("core.screenact.focus_app", return_value=SimpleNamespace(ok=True, error="")), patch(
            "core.screenview.look", return_value=SimpleNamespace(app="chrome.exe", title="Google Chrome", pid=42)
        ), patch(
            "actions.computer_control.computer_control", return_value="status=done action=screen_click"
        ) as desktop:
            result = browser_control._native_desktop_action(
                "smart_click", {"description": "New Post"}, "chrome"
            )
        self.assertIn("status=done", result)
        self.assertEqual(
            desktop.call_args.kwargs["parameters"],
            {"action": "screen_click", "target_app": "chrome", "description": "New Post"},
        )

    def test_native_launch_confirms_blogger_when_visible_window_title_matches(self):
        windows = [
            (321, "chrome.exe", "Blogger: Posts - Google Chrome"),
        ]
        with patch("core.appidentity.running", return_value=True), patch(
            "core.screenview.front_windows", return_value=windows
        ):
            result = browser_control._native_outcome(
                "chrome", "https://www.blogger.com/blog/posts/123"
            )
        self.assertIn("status=done", result)
        self.assertIn("verification=", result)
        self.assertIn("Blogger: Posts", result)

    def test_native_launch_does_not_claim_page_open_from_process_only(self):
        with patch("core.appidentity.running", return_value=True), patch(
            "core.screenview.front_windows", return_value=[(321, "chrome.exe", "New Tab - Google Chrome")]
        ), patch("actions.browser_control.time.sleep", return_value=None):
            result = browser_control._native_outcome(
                "chrome", "https://www.blogger.com/blog/posts/123"
            )
        self.assertIn("status=unverified", result)
        self.assertIn("did not confirm the requested site", result)

    def test_explicit_chrome_never_falls_back_to_default_edge(self):
        with patch.object(browser_control, "_OS", "Windows"), patch.object(
            browser_control, "_resolve_browser",
            return_value={"engine": "chromium", "exe": None, "channel": "chrome"},
        ), patch.object(browser_control, "_find_exe_windows", return_value=None), patch(
            "os.startfile", create=True
        ) as default_launch:
            result = browser_control._open_native("https://example.test", "chrome")
        self.assertIn("status=failed", result)
        self.assertIn("did not substitute another browser", result)
        default_launch.assert_not_called()

    def test_chrome_request_refuses_to_control_edge_after_focus(self):
        with patch("core.screenact.focus_app", return_value=SimpleNamespace(ok=True, error="")), patch(
            "core.screenview.look",
            return_value=SimpleNamespace(app="msedge.exe", title="Microsoft Edge", pid=77),
        ), patch("actions.computer_control.computer_control") as desktop:
            result = browser_control._native_desktop_action(
                "smart_click", {"description": "New tab"}, "chrome"
            )
        desktop.assert_not_called()
        self.assertIn("foreground window is edge", result)

    def test_new_tab_in_running_chrome_uses_verified_ctrl_t_not_a_second_launch(self):
        with patch.object(browser_control._registry, "has", return_value=False), \
             patch("actions.browser_control.appidentity.running", return_value=True), \
             patch.object(browser_control, "_native_desktop_action",
                          return_value="status=done action=hotkey") as native, \
             patch.object(browser_control, "_open_native") as launch:
            result = browser_control.browser_control(
                parameters={"action": "new_tab", "browser": "chrome"}
            )
        self.assertIn("status=done", result)
        native.assert_called_once()
        self.assertEqual(native.call_args.args[:3], (
            "new_tab", {"action": "new_tab", "browser": "chrome"}, "chrome"
        ))
        launch.assert_not_called()

    def test_new_tab_opens_chrome_when_it_is_not_running(self):
        with patch.object(browser_control._registry, "has", return_value=False), \
             patch("actions.browser_control.appidentity.running", return_value=False), \
             patch.object(browser_control, "_open_native",
                          return_value="status=unverified browser=chrome") as launch, \
             patch.object(browser_control, "_native_desktop_action") as native:
            result = browser_control.browser_control(
                parameters={"action": "new_tab", "browser": "chrome"}
            )
        self.assertIn("status=unverified", result)
        launch.assert_called_once_with("", "chrome")
        native.assert_not_called()

    def test_css_selector_is_refused_for_the_users_ordinary_browser(self):
        with patch("core.screenact.focus_app", return_value=SimpleNamespace(ok=True, error="")), patch(
            "core.screenview.look", return_value=SimpleNamespace(app="chrome.exe", title="Google Chrome", pid=42)
        ), patch(
            "actions.computer_control.computer_control"
        ) as desktop:
            result = browser_control._native_desktop_action(
                "click", {"selector": "#publish", "description": "Publish"}, "chrome"
            )
        desktop.assert_not_called()
        self.assertIn("CSS selectors cannot target", result)

    def test_smart_type_requires_a_visible_field_description(self):
        with patch("core.screenact.focus_app", return_value=SimpleNamespace(ok=True, error="")), patch(
            "core.screenview.look", return_value=SimpleNamespace(app="chrome.exe", title="Google Chrome", pid=42)
        ), patch(
            "actions.computer_control.computer_control"
        ) as desktop:
            result = browser_control._native_desktop_action(
                "smart_type", {"text": "hello"}, "chrome"
            )
        desktop.assert_not_called()
        self.assertIn("supply the visible field label", result)

    def test_smart_type_clicks_named_field_before_typing(self):
        calls = []
        def desktop(**kwargs):
            calls.append(kwargs["parameters"])
            return "status=done action=screen_click" if len(calls) == 1 else "status=done action=smart_type"

        with patch("core.screenact.focus_app", return_value=SimpleNamespace(ok=True, error="")), patch(
            "core.screenview.look", return_value=SimpleNamespace(app="chrome.exe", title="Google Chrome", pid=42)
        ), patch(
            "actions.computer_control.computer_control", side_effect=desktop
        ):
            result = browser_control._native_desktop_action(
                "smart_type",
                {"description": "Search", "text": "Central Cee", "clear_first": True},
                "chrome",
            )
        self.assertIn("status=done", result)
        self.assertEqual(calls[0]["action"], "screen_click")
        self.assertEqual(calls[0]["description"], "Search")
        self.assertEqual(calls[1]["action"], "smart_type")
        self.assertEqual(calls[1]["text"], "Central Cee")
        self.assertTrue(calls[1]["clear_first"])


class BrowserSessionTargetSafetyTests(unittest.IsolatedAsyncioTestCase):
    def _session(self, page):
        session = object.__new__(browser_control._BrowserSession)
        session._get_page = AsyncMock(return_value=page)
        session._page_fingerprint = AsyncMock(
            side_effect=[
                (page.url, "Example", "before"),
                (page.url, "Example", "after"),
            ]
        )
        return session

    async def test_unique_actionable_ignores_hidden_and_disabled_matches(self):
        hidden = FakeElement(visible=False)
        disabled = FakeElement(enabled=False)
        expected = FakeElement()
        target, state, count = await browser_control._unique_actionable(
            FakeLocator([hidden, disabled, expected])
        )
        self.assertIs(target, expected)
        self.assertEqual((state, count), ("one", 1))

    async def test_unique_actionable_reports_duplicate_visible_controls(self):
        target, state, count = await browser_control._unique_actionable(
            FakeLocator([FakeElement(), FakeElement()])
        )
        self.assertIsNone(target)
        self.assertEqual((state, count), ("ambiguous", 2))

    async def test_smart_click_refuses_duplicate_controls_without_clicking(self):
        first, second = FakeElement(), FakeElement()
        page = FakePage(roles={("button", "Publish"): FakeLocator([first, second])})
        session = self._session(page)
        result = await session.smart_click("Publish")
        self.assertIn("more than one", result)
        self.assertEqual((first.clicks, second.clicks), (0, 0))

    async def test_smart_type_refuses_duplicate_fields_without_typing(self):
        first, second = FakeElement(), FakeElement()
        page = FakePage(placeholders={"Search": FakeLocator([first, second])})
        session = self._session(page)
        result = await session.smart_type("Search", "Central Cee")
        self.assertIn("more than one", result)
        self.assertEqual((first.fills, second.fills), (0, 0))

    async def test_type_text_refuses_ambiguous_selector(self):
        first, second = FakeElement(), FakeElement()
        page = FakePage(selectors={"input[name=q]": FakeLocator([first, second])})
        session = self._session(page)
        result = await session.type_text("input[name=q]", "hello")
        self.assertIn("ambiguous", result)
        self.assertEqual((first.fills, second.fills), (0, 0))

    async def test_fill_form_preflights_all_fields_before_typing(self):
        first = FakeElement()
        second_a, second_b = FakeElement(), FakeElement()
        page = FakePage(selectors={
            "#name": FakeLocator([first]),
            "#email": FakeLocator([second_a, second_b]),
        })
        session = self._session(page)
        result = await session.fill_form({"#name": "Alex", "#email": "a@example.test"})
        self.assertIn("ambiguous", result)
        self.assertEqual(first.fills, 0)
        self.assertEqual((second_a.fills, second_b.fills), (0, 0))

    async def test_smart_type_verifies_exact_field_value(self):
        field = FakeElement()
        page = FakePage(placeholders={"Search": FakeLocator([field])})
        session = self._session(page)
        result = await session.smart_type("Search", "Central Cee")
        self.assertIn("status=done", result)
        self.assertEqual(field.value, "Central Cee")
        self.assertEqual(field.fills, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
