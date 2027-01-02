from core import computer_use


def test_full_session_access_is_not_granted_until_ui_confirmation(monkeypatch):
    computer_use.reset_session_permissions()
    from core import confirm

    pending = {}

    def fake_request(**kwargs):
        pending.update(kwargs)
        return "[CONFIRMATION_PENDING]"

    monkeypatch.setattr(confirm, "pending_title", lambda: "")
    monkeypatch.setattr(confirm, "request", fake_request)

    result = computer_use.request_full_session_access()

    assert result == "[CONFIRMATION_PENDING]"
    assert not computer_use.full_session_access_enabled()
    assert not computer_use.is_allowed("chrome")
    assert pending["key"] == "computer_use:full_session"
    assert "session" in pending["detail"].lower()

    approved_result = pending["run"]()

    assert computer_use.full_session_access_enabled()
    assert computer_use.is_allowed("chrome")
    assert computer_use.is_allowed("firefox")
    assert "ENABLED" in approved_result


def test_full_session_access_can_be_revoked_and_expires_on_reset(monkeypatch):
    computer_use.reset_session_permissions()
    from core import confirm

    pending = {}

    def fake_request(**kwargs):
        pending.update(kwargs)
        return "[CONFIRMATION_PENDING]"

    monkeypatch.setattr(confirm, "pending_title", lambda: "")
    monkeypatch.setattr(confirm, "request", fake_request)

    computer_use.request_full_session_access()
    pending["run"]()

    assert computer_use.is_allowed("notepad.exe")
    assert computer_use.revoke_all() == 1
    assert not computer_use.full_session_access_enabled()
    assert not computer_use.is_allowed("notepad.exe")

    computer_use.reset_session_permissions()
    assert not computer_use.full_session_access_enabled()
    assert computer_use.allowed_apps() == ()


def test_existing_app_grants_remain_supported():
    computer_use.reset_session_permissions()
    with computer_use._LOCK:
        computer_use._SESSION_ALLOWED.add("chrome")

    assert computer_use.is_allowed("chrome")
    assert not computer_use.is_allowed("firefox")
    computer_use.reset_session_permissions()
