"""Per-install companion pairing token storage."""

from __future__ import annotations

import os
import platform as host_platform
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

KEYRING_SERVICE = "MIDCRUSH JARVIS Companion"
KEYRING_ACCOUNT = "local-pairing-token"
ENV_TOKEN_NAME = "JARVIS_COMPANION_TOKEN"


class KeyringBackend(Protocol):
    def get_password(self, service: str, username: str) -> str | None: ...
    def set_password(self, service: str, username: str, password: str) -> None: ...


@dataclass(frozen=True, slots=True)
class PairingToken:
    token: str
    created: bool


def get_or_create_pairing_token(
    *,
    environ: Mapping[str, str] | None = None,
    keyring_backend: KeyringBackend | None = None,
    platform_name: str | None = None,
) -> PairingToken:
    """Read an explicit token or create/reuse a Windows Credential Manager secret.

    On non-Windows systems, only an explicitly configured environment token is
    accepted. This avoids silently creating an ephemeral token that would change
    every time the development service restarts.
    """

    environment = os.environ if environ is None else environ
    configured = environment.get(ENV_TOKEN_NAME, "").strip()
    if configured:
        return PairingToken(token=configured, created=False)

    current_platform = platform_name or host_platform.system().lower()
    if current_platform not in {"win32", "windows"}:
        raise RuntimeError(
            "Set JARVIS_COMPANION_TOKEN for development or run the companion on Windows Credential Manager."
        )

    backend = keyring_backend
    if backend is None:
        try:
            import keyring as backend  # type: ignore[no-redef]
        except ImportError as exc:  # pragma: no cover - optional Windows dependency
            raise RuntimeError(
                "Windows keyring support requires the 'windows' companion extra."
            ) from exc

    try:
        existing = backend.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
        if existing:
            return PairingToken(token=existing, created=False)

        token = secrets.token_urlsafe(32)
        backend.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, token)
        return PairingToken(token=token, created=True)
    except Exception as exc:
        raise RuntimeError("Could not access Windows Credential Manager for companion pairing.") from exc
