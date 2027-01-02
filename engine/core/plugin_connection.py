"""Pure helpers for honest plugin connection labels.

A plugin being enabled or having saved settings is not proof that its remote
service accepted the credentials. Only an explicit successful test is shown as
CONNECTED, and that result expires after one day.
"""
from __future__ import annotations

CONNECTION_TTL_SECONDS = 24 * 60 * 60


def classify_connection_failure(message: str) -> str:
    """Classify a connector failure without retaining its potentially sensitive text."""
    text = str(message or "").casefold()
    if any(term in text for term in (
        "expired", "invalid token", "rejected", "unauthorized", "unauthorised",
        "sign-in has expired", "reconnect", "invalid_grant", "token has been revoked",
    )):
        return "reauth_required"
    if any(term in text for term in (
        "forbidden", "permission", "access denied", "denied access", "insufficient scope",
        "insufficient permission", "not authorized to access",
    )):
        return "permission_denied"
    if any(term in text for term in (
        "timeout", "timed out", "connection error", "network", "unreachable",
        "temporarily unavailable", "service unavailable", "name resolution",
    )):
        return "service_unavailable"
    return "failed"


def safe_connection_result(ok: bool, message: str = "") -> str:
    """Return UI-safe text; never echo raw provider exceptions or response bodies."""
    if ok:
        return "Connection verified successfully."
    category = classify_connection_failure(message)
    return {
        "reauth_required": "The saved sign-in was rejected or expired. Reconnect this account in Plugin Settings.",
        "permission_denied": "The service denied access. Review the account or token permissions in Plugin Settings.",
        "service_unavailable": "The service or network did not respond. Check connectivity and retry the test.",
        "failed": "The connection test failed. Check the settings and retry; sensitive provider details were hidden.",
    }[category]


def connection_summary(enabled: bool, settings: dict | None,
                       values: dict | None, state: dict | None,
                       now: float | None = None) -> tuple[str, str]:
    """Return (short UI status, explanation) without making network requests."""
    import time

    if not enabled:
        return "DISABLED", "This plugin is switched off."
    if not isinstance(settings, dict):
        return "NOT VERIFIED", "No connection settings or verification action are declared."

    state = state if isinstance(state, dict) else {}
    checked_at = state.get("checked_at")
    try:
        age = float(now if now is not None else time.time()) - float(checked_at)
    except (TypeError, ValueError):
        age = None

    if state.get("status") == "connected":
        if age is not None and 0 <= age <= CONNECTION_TTL_SECONDS:
            return "CONNECTED", str(state.get("message") or "Connection test passed recently.")
        return "VERIFY AGAIN", "The previous successful test is older than 24 hours."
    failure_status = state.get("status")
    if failure_status in {"failed", "reauth_required", "permission_denied", "service_unavailable"}:
        if age is not None and 0 <= age <= CONNECTION_TTL_SECONDS:
            if failure_status == "reauth_required":
                return "RECONNECT REQUIRED", "The service rejected or expired the saved credential. Reconnect in Plugin Settings."
            if failure_status == "permission_denied":
                return "CHECK PERMISSIONS", "The service denied access. Review the account or token permissions in Plugin Settings."
            if failure_status == "service_unavailable":
                return "SERVICE UNAVAILABLE", "The service or network did not respond. Retry the connection test."
            return "CONNECTION FAILED", str(state.get("message") or "The last connection test failed.")
        return "VERIFY AGAIN", "The previous failure is older than 24 hours; run a new test."

    values = values if isinstance(values, dict) else {}
    fields = settings.get("fields")
    fields = fields if isinstance(fields, list) else []
    required = [
        f for f in fields
        if isinstance(f, dict) and f.get("required", True) is not False
        and f.get("optional") is not True
    ]
    missing = [
        str(f.get("label") or f.get("key") or "required setting")
        for f in required
        if not str(values.get(str(f.get("key") or "")) or f.get("default") or "").strip()
    ]
    action = settings.get("action")
    can_test = isinstance(action, dict) and callable(action.get("run"))

    if missing:
        return "NEEDS SETUP", "Missing: " + ", ".join(missing[:3])
    if can_test and fields:
        return "READY TO TEST", "Settings are present, but the service has not been verified."
    if can_test:
        return "LINK / TEST", "Use the settings panel to link the account and verify access."
    if fields:
        return "CONFIGURED", "Settings are present; this plugin does not provide a connection test."
    return "NOT VERIFIED", "No connection test has been recorded."
