import pytest

from jarvis_companion.pairing import (
    KEYRING_ACCOUNT,
    KEYRING_SERVICE,
    PairingToken,
    get_or_create_pairing_token,
)


class FakeKeyring:
    def __init__(self, value: str | None = None) -> None:
        self.value = value
        self.writes: list[tuple[str, str, str]] = []

    def get_password(self, service: str, username: str) -> str | None:
        return self.value

    def set_password(self, service: str, username: str, password: str) -> None:
        self.writes.append((service, username, password))
        self.value = password


def test_environment_token_is_used_without_writing_keyring() -> None:
    store = FakeKeyring()
    result = get_or_create_pairing_token(
        environ={"JARVIS_COMPANION_TOKEN": "preconfigured-token"},
        keyring_backend=store,
        platform_name="win32",
    )

    assert result == PairingToken(token="preconfigured-token", created=False)
    assert store.writes == []


def test_existing_windows_credential_is_reused() -> None:
    store = FakeKeyring("stored-pairing-token")
    result = get_or_create_pairing_token(
        environ={},
        keyring_backend=store,
        platform_name="win32",
    )

    assert result == PairingToken(token="stored-pairing-token", created=False)
    assert store.writes == []


def test_first_run_generates_and_persists_high_entropy_token() -> None:
    store = FakeKeyring()
    result = get_or_create_pairing_token(
        environ={},
        keyring_backend=store,
        platform_name="win32",
    )

    assert result.created is True
    assert len(result.token) >= 40
    assert store.writes == [(KEYRING_SERVICE, KEYRING_ACCOUNT, result.token)]
    assert store.value == result.token


def test_environment_lookup_ignores_blank_tokens_and_uses_keyring() -> None:
    store = FakeKeyring("saved-token")
    result = get_or_create_pairing_token(
        environ={"JARVIS_COMPANION_TOKEN": "  "},
        keyring_backend=store,
        platform_name="windows",
    )

    assert result == PairingToken(token="saved-token", created=False)


def test_pairing_token_is_not_generated_on_non_windows_without_explicit_env_token() -> None:
    with pytest.raises(RuntimeError, match="Windows Credential Manager"):
        get_or_create_pairing_token(environ={}, keyring_backend=FakeKeyring(), platform_name="linux")


def test_missing_keyring_backend_is_reported_on_windows() -> None:
    with pytest.raises(RuntimeError, match="keyring"):
        get_or_create_pairing_token(environ={}, keyring_backend=None, platform_name="win32")
