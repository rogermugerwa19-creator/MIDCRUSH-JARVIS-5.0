import pytest

from jarvis_companion.desktop import (
    get_running_window_titles,
    open_allowlisted_app,
)


def test_notepad_uses_fixed_executable_and_disables_shell() -> None:
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_popen(args: list[str], **kwargs: object) -> object:
        calls.append((args, kwargs))
        return object()

    result = open_allowlisted_app(
        "notepad",
        window_titles=[],
        popen=fake_popen,
        browser_open=lambda _url: True,
        platform_name="win32",
    )

    assert result.app_id == "notepad"
    assert result.status == "started"
    assert calls == [(["notepad.exe"], {"shell": False, "close_fds": True})]


def test_calculator_uses_fixed_executable_and_disables_shell() -> None:
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_popen(args: list[str], **kwargs: object) -> object:
        calls.append((args, kwargs))
        return object()

    result = open_allowlisted_app(
        "calculator",
        window_titles=[],
        popen=fake_popen,
        browser_open=lambda _url: True,
        platform_name="win32",
    )

    assert result.status == "started"
    assert calls == [(["calc.exe"], {"shell": False, "close_fds": True})]


def test_browser_opens_only_the_fixed_blank_page_without_shell() -> None:
    opened: list[str] = []
    popen_calls: list[list[str]] = []

    result = open_allowlisted_app(
        "browser",
        window_titles=[],
        popen=lambda args, **_kwargs: popen_calls.append(args),
        browser_open=lambda url: opened.append(url) is None,
        platform_name="win32",
    )

    assert result.status == "started"
    assert opened == ["about:blank"]
    assert popen_calls == []


def test_already_running_application_is_not_launched_again() -> None:
    popen_calls: list[list[str]] = []
    result = open_allowlisted_app(
        "notepad",
        window_titles=["Untitled - Notepad"],
        popen=lambda args, **_kwargs: popen_calls.append(args),
        browser_open=lambda _url: True,
        platform_name="win32",
    )

    assert result.status == "already_running"
    assert popen_calls == []


def test_unknown_app_id_is_rejected_before_any_launcher_runs() -> None:
    popen_calls: list[list[str]] = []
    with pytest.raises(ValueError):
        open_allowlisted_app(
            "powershell",
            window_titles=[],
            popen=lambda args, **_kwargs: popen_calls.append(args),
            browser_open=lambda _url: True,
            platform_name="win32",
        )

    assert popen_calls == []


def test_windows_executable_is_not_launched_on_another_platform() -> None:
    popen_calls: list[list[str]] = []
    with pytest.raises(RuntimeError):
        open_allowlisted_app(
            "notepad",
            window_titles=[],
            popen=lambda args, **_kwargs: popen_calls.append(args),
            browser_open=lambda _url: True,
            platform_name="linux",
        )

    assert popen_calls == []


def test_window_discovery_returns_empty_outside_windows() -> None:
    assert get_running_window_titles(platform_name="linux") == set()
