"""Small Windows-DPAPI secret store for plugin credentials.

Secrets are encrypted for the current Windows user and never written to
config/api_keys.json or committed to the repository.
"""
from __future__ import annotations

import os
import re
from pathlib import Path


def _path(name: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", str(name or "")):
        raise ValueError("Invalid secret name.")
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("Secure plugin credentials require Windows LOCALAPPDATA.")
    folder = Path(local) / "MIDCRUSH-JARVIS" / "credentials"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{name}.dpapi"


def _wincrypt():
    try:
        import win32crypt
    except ImportError as exc:
        raise RuntimeError("Windows DPAPI support is unavailable; install pywin32.") from exc
    return win32crypt


def save_secret(name: str, value: str) -> None:
    value = str(value or "")
    if not value:
        return
    path = _path(name)
    encrypted = _wincrypt().CryptProtectData(
        value.encode("utf-8"), f"MIDCRUSH-JARVIS plugin secret: {name}",
        None, None, None, 0,
    )[1]
    temp = path.with_suffix(".tmp")
    temp.write_bytes(encrypted)
    os.replace(temp, path)


def load_secret(name: str) -> str | None:
    path = _path(name)
    if not path.exists():
        return None
    raw = _wincrypt().CryptUnprotectData(
        path.read_bytes(), None, None, None, 0
    )[1]
    return raw.decode("utf-8")


def delete_secret(name: str) -> bool:
    path = _path(name)
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False
