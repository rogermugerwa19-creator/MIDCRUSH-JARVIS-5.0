from actions import computer_control as control


def test_grant_full_control_routes_to_session_permission_request(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "core.computer_use.request_full_session_access",
        lambda player=None: calls.append(player) or "[CONFIRMATION_PENDING]",
    )

    player = object()
    result = control.computer_control({"action": "grant_full_control"}, player=player)

    assert result == "[CONFIRMATION_PENDING]"
    assert calls == [player]


def test_revoke_full_control_clears_session_permissions(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "core.computer_use.revoke_all",
        lambda: calls.append(True) or 3,
    )

    result = control.computer_control({"action": "revoke_full_control"})

    assert calls == [True]
    assert "revoked" in result.lower()
    assert "3" in result


def test_full_control_status_reports_permission_state(monkeypatch):
    monkeypatch.setattr(
        "core.computer_use.full_session_access_status",
        lambda: "JERVIS broad desktop access is ENABLED for this running session.",
    )

    result = control.computer_control({"action": "full_control_status"})

    assert "ENABLED" in result



def test_tool_guides_agent_to_reuse_session_wide_approval():
    description = control.TOOL["description"].lower()
    assert "grant_full_control" in description
    assert "after approval" in description
    assert "without asking for separate app-access approval again" in description
