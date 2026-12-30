import pytest

from jarvis_companion.app_catalog import (
    APP_CATALOG,
    get_app_definition,
    list_supported_apps,
)


def test_catalog_contains_only_the_three_supported_first_release_apps() -> None:
    assert set(APP_CATALOG) == {"notepad", "calculator", "browser"}


def test_application_targets_are_fixed_in_code() -> None:
    assert get_app_definition("notepad").command == ("notepad.exe",)
    assert get_app_definition("calculator").command == ("calc.exe",)
    assert get_app_definition("browser").browser_url == "about:blank"


def test_running_app_status_uses_read_only_window_titles() -> None:
    apps = list_supported_apps([
        "Untitled - Notepad",
        "Calculator",
        "Google Chrome",
    ])

    running = {app["id"] for app in apps if app["running"]}
    assert running == {"notepad", "calculator", "browser"}


def test_running_app_matching_is_case_insensitive() -> None:
    apps = list_supported_apps(["Untitled - NOTEPAD"])
    status = {app["id"]: app["running"] for app in apps}

    assert status["notepad"] is True
    assert status["calculator"] is False
    assert status["browser"] is False


def test_no_window_titles_means_no_supported_app_is_running() -> None:
    apps = list_supported_apps([])
    assert all(app["running"] is False for app in apps)


@pytest.mark.parametrize("app_id", ["powershell", "../../notepad", "notepad.exe && calc.exe", ""])
def test_unknown_or_command_like_ids_have_no_catalog_entry(app_id: str) -> None:
    with pytest.raises(ValueError):
        get_app_definition(app_id)
