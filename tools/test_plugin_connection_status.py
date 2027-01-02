"""Tests for the Plugins Hub's verified connection-state labels."""
from core.plugin_connection import connection_summary, CONNECTION_TTL_SECONDS


def test_disabled_is_not_reported_as_connected():
    label, _ = connection_summary(False, {"fields": []}, {}, {"status": "connected", "checked_at": 100}, now=110)
    assert label == "DISABLED"


def test_recent_success_is_connected():
    label, detail = connection_summary(
        True, {"fields": []}, {},
        {"status": "connected", "message": "Account verified.", "checked_at": 100},
        now=110,
    )
    assert label == "CONNECTED"
    assert detail == "Account verified."


def test_old_success_requires_reverification():
    label, _ = connection_summary(
        True, {"fields": []}, {},
        {"status": "connected", "checked_at": 100},
        now=100 + CONNECTION_TTL_SECONDS + 1,
    )
    assert label == "VERIFY AGAIN"


def test_recent_failure_is_visible():
    label, detail = connection_summary(
        True, {"fields": []}, {},
        {"status": "failed", "message": "Token rejected.", "checked_at": 100},
        now=110,
    )
    assert label == "CONNECTION FAILED"
    assert detail == "Token rejected."


def test_missing_required_field_needs_setup():
    label, detail = connection_summary(
        True,
        {"fields": [{"key": "token", "label": "Access token", "type": "secret"}],
         "action": {"run": lambda values: (True, "ok")}},
        {},
        {},
        now=100,
    )
    assert label == "NEEDS SETUP"
    assert "Access token" in detail


def test_present_required_field_is_ready_but_not_connected():
    label, _ = connection_summary(
        True,
        {"fields": [{"key": "token", "label": "Access token", "type": "secret"}],
         "action": {"run": lambda values: (True, "ok")}},
        {"token": "protected-value"},
        {},
        now=100,
    )
    assert label == "READY TO TEST"


def test_no_field_link_integration_is_not_falsely_connected():
    label, _ = connection_summary(
        True, {"fields": [], "action": {"run": lambda values: (True, "ok")}},
        {}, {}, now=100,
    )
    assert label == "LINK / TEST"


def test_optional_fields_do_not_block_test():
    label, _ = connection_summary(
        True,
        {"fields": [{"key": "token", "label": "Token", "optional": True}],
         "action": {"run": lambda values: (True, "ok")}},
        {},
        {},
        now=100,
    )
    assert label == "READY TO TEST"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("All plugin connection status tests passed.")
