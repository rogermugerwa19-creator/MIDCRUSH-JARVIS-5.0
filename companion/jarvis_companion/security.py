"""Security checks shared by the local Windows companion API."""

from __future__ import annotations

from hmac import compare_digest
from urllib.parse import urlsplit

from fastapi import HTTPException

COMPANION_TOKEN_HEADER = "x-jarvis-companion-token"


def require_companion_token(token: str | None, expected_token: str) -> None:
    """Require a valid per-install companion token using constant-time comparison."""

    if not expected_token:
        raise HTTPException(status_code=503, detail="Companion pairing is not configured.")

    if token is None or not compare_digest(token, expected_token):
        raise HTTPException(status_code=401, detail="A valid companion pairing token is required.")


def _normalize_origin(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Origin must be an absolute HTTP(S) origin.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Credentials are not allowed in an origin.")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("Origin must not contain a path, query, or fragment.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Origin contains an invalid port.") from exc

    scheme = parsed.scheme.lower()
    host = parsed.hostname.lower()
    default_port = 80 if scheme == "http" else 443
    port_part = "" if port is None or port == default_port else f":{port}"
    host_part = f"[{host}]" if ":" in host else host
    return f"{scheme}://{host_part}{port_part}"


def require_allowed_origin(
    origin: str | None,
    allowed_origin: str,
    *,
    require_origin: bool = False,
) -> None:
    """Reject non-configured browser origins; optionally require an Origin header."""

    if origin is None:
        if require_origin:
            raise HTTPException(status_code=403, detail="An allowed browser origin is required.")
        return

    try:
        received = _normalize_origin(origin)
        expected = _normalize_origin(allowed_origin)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="The request origin is not allowed.") from exc

    if not compare_digest(received, expected):
        raise HTTPException(status_code=403, detail="The request origin is not allowed.")


def require_json_content_type(content_type: str | None) -> None:
    """Accept only application/json request bodies."""

    media_type = (content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise HTTPException(status_code=415, detail="Content-Type must be application/json.")


def require_loopback_host(host: str | None) -> None:
    """Allow only loopback Host headers to prevent DNS-rebinding access."""

    if not host:
        raise HTTPException(status_code=400, detail="A local Host header is required.")

    try:
        hostname = urlsplit(f"//{host}").hostname
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid Host header.") from exc

    if hostname is None or hostname.lower() not in {"127.0.0.1", "localhost"}:
        raise HTTPException(status_code=400, detail="The companion accepts loopback requests only.")
