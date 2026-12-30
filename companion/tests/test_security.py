import pytest
from fastapi import HTTPException

from jarvis_companion.security import (
    require_allowed_origin,
    require_companion_token,
    require_json_content_type,
    require_loopback_host,
)


def test_missing_companion_token_is_rejected() -> None:
    with pytest.raises(HTTPException) as error:
        require_companion_token(None, "correct-test-token")

    assert error.value.status_code == 401


def test_wrong_companion_token_is_rejected() -> None:
    with pytest.raises(HTTPException) as error:
        require_companion_token("wrong-token", "correct-test-token")

    assert error.value.status_code == 401


def test_valid_companion_token_is_accepted() -> None:
    assert require_companion_token("correct-test-token", "correct-test-token") is None


def test_unconfigured_companion_token_is_a_server_error() -> None:
    with pytest.raises(HTTPException) as error:
        require_companion_token("some-token", "")

    assert error.value.status_code == 503


def test_exact_configured_origin_is_accepted() -> None:
    assert require_allowed_origin(
        "https://midcrush.example",
        "https://midcrush.example",
        require_origin=True,
    ) is None


def test_cross_origin_request_is_rejected() -> None:
    with pytest.raises(HTTPException) as error:
        require_allowed_origin(
            "https://untrusted.example",
            "https://midcrush.example",
            require_origin=True,
        )

    assert error.value.status_code == 403


def test_missing_origin_is_rejected_when_required() -> None:
    with pytest.raises(HTTPException) as error:
        require_allowed_origin(
            None,
            "http://localhost:3000",
            require_origin=True,
        )

    assert error.value.status_code == 403


def test_missing_origin_is_allowed_for_token_authenticated_get() -> None:
    assert require_allowed_origin(
        None,
        "http://localhost:3000",
        require_origin=False,
    ) is None


def test_origin_with_path_is_rejected() -> None:
    with pytest.raises(HTTPException) as error:
        require_allowed_origin(
            "https://midcrush.example/path",
            "https://midcrush.example",
            require_origin=True,
        )

    assert error.value.status_code == 403


def test_application_json_content_type_is_accepted() -> None:
    assert require_json_content_type("application/json; charset=utf-8") is None


@pytest.mark.parametrize("content_type", [None, "text/plain", "application/x-www-form-urlencoded"])
def test_non_json_content_types_are_rejected(content_type: str | None) -> None:
    with pytest.raises(HTTPException) as error:
        require_json_content_type(content_type)

    assert error.value.status_code == 415


@pytest.mark.parametrize("host", ["127.0.0.1:8765", "localhost:8765", "localhost"])
def test_loopback_hosts_are_accepted(host: str) -> None:
    assert require_loopback_host(host) is None


@pytest.mark.parametrize("host", ["example.com", "localhost.attacker.example", "127.0.0.1.attacker.example", None])
def test_non_loopback_hosts_are_rejected(host: str | None) -> None:
    with pytest.raises(HTTPException) as error:
        require_loopback_host(host)

    assert error.value.status_code == 400
