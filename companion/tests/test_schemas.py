import pytest
from pydantic import ValidationError

from jarvis_companion.schemas import OpenAppRequest


@pytest.mark.parametrize("app_id", ["notepad", "calculator", "browser"])
def test_known_app_ids_are_accepted(app_id: str) -> None:
    request = OpenAppRequest.model_validate({"appId": app_id})

    assert request.appId == app_id


@pytest.mark.parametrize(
    "app_id",
    [
        "",
        "powershell",
        "../../notepad",
        r"C:\\Windows\\notepad.exe",
        "notepad.exe && calc.exe",
        "browser; whoami",
        7,
        None,
    ],
)
def test_unknown_or_command_like_app_ids_are_rejected(app_id: object) -> None:
    with pytest.raises(ValidationError):
        OpenAppRequest.model_validate({"appId": app_id})


def test_extra_command_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        OpenAppRequest.model_validate({
            "appId": "notepad",
            "command": "powershell.exe"
        })


def test_unknown_request_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        OpenAppRequest.model_validate({
            "appId": "calculator",
            "path": "C:/private/file.txt"
        })
