from core.plugin_connection import connection_summary


SETTINGS = {"fields": [], "action": {"run": lambda _values: (True, "ok")}}


def test_success_is_connected_only_while_fresh():
    status, _ = connection_summary(True, SETTINGS, {}, {"status": "connected", "checked_at": 100}, now=101)
    assert status == "CONNECTED"
    status, _ = connection_summary(True, SETTINGS, {}, {"status": "connected", "checked_at": 100}, now=100 + 86401)
    assert status == "VERIFY AGAIN"


def test_auth_failure_prompts_reconnect_without_storing_raw_error():
    status, detail = connection_summary(
        True, SETTINGS, {},
        {"status": "reauth_required", "checked_at": 100, "message": "generic failure"},
        now=101,
    )
    assert status == "RECONNECT REQUIRED"
    assert "Reconnect" in detail


def test_permission_failure_is_distinguished():
    status, detail = connection_summary(
        True, SETTINGS, {},
        {"status": "permission_denied", "checked_at": 100},
        now=101,
    )
    assert status == "CHECK PERMISSIONS"
    assert "permissions" in detail


def test_network_failure_is_retryable():
    status, detail = connection_summary(
        True, SETTINGS, {},
        {"status": "service_unavailable", "checked_at": 100},
        now=101,
    )
    assert status == "SERVICE UNAVAILABLE"
    assert "Retry" in detail


def test_unknown_failure_remains_generic():
    status, _ = connection_summary(
        True, SETTINGS, {},
        {"status": "failed", "checked_at": 100},
        now=101,
    )
    assert status == "CONNECTION FAILED"


def test_provider_error_text_is_never_echoed_to_the_ui():
    from core.plugin_connection import safe_connection_result
    secret_error = "invalid_grant: refresh_token=VERY_SECRET_VALUE"
    message = safe_connection_result(False, secret_error)
    assert "VERY_SECRET_VALUE" not in message
    assert "refresh_token" not in message
    assert "Reconnect" in message


def test_connection_failure_classification_covers_provider_categories():
    from core.plugin_connection import classify_connection_failure
    assert classify_connection_failure("invalid_grant") == "reauth_required"
    assert classify_connection_failure("403 insufficient scope") == "permission_denied"
    assert classify_connection_failure("service unavailable timeout") == "service_unavailable"
    assert classify_connection_failure("unexpected response") == "failed"


def test_success_message_is_generic():
    from core.plugin_connection import safe_connection_result
    assert safe_connection_result(True, "account=user@example.com") == "Connection verified successfully."
