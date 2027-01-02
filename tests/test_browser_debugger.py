from actions.browser_debugger import (
    _browser_recovery_plan, _diagnostic_hints, _page_snapshot, _safe_diagnostic_text, _safe_url,
)


class _FakePage:
    def __init__(self):
        self.script = ""

    def evaluate(self, script):
        self.script = script
        return {
            "title": "Example",
            "url": "https://example.test/page?session=secret",
            "ready_state": "complete",
            "html_bytes": 1200,
            "images": 2,
            "broken_images": [],
            "forms": 1,
            "controls": 4,
            "invisible_controls": 0,
            "resource_count": 3,
            "failed_resources": [
                {
                    "name": "https://cdn.example.test/app.js",
                    "status": 503,
                    "duration_ms": 220,
                }
            ],
            "slow_resources": [],
            "dom_content_loaded_ms": 310,
            "load_complete_ms": 620,
        }


def test_safe_url_removes_query_fragment_and_user_info():
    assert _safe_url(
        "https://user:password@example.test/path?token=secret#section"
    ) == "https://example.test/path"


def test_safe_url_preserves_local_devtools_websocket_host_and_port():
    assert _safe_url("ws://127.0.0.1:9222/devtools/browser/abc?token=x") == (
        "ws://127.0.0.1:9222/devtools/browser/abc"
    )


def test_page_snapshot_collects_completed_http_resource_failures():
    page = _FakePage()
    snapshot = _page_snapshot(page)

    assert snapshot["failed_resources"][0]["status"] == 503
    assert snapshot["failed_resources"][0]["name"].endswith("/app.js")
    assert "responseStatus" in page.script
    assert "failedResources" in page.script
    assert "map(s => safeResourceName(s))" in page.script



def test_browser_control_debug_action_routes_to_read_only_browser_diagnostics(monkeypatch):
    import actions.diagnostics as diagnostics_module
    from actions.browser_control import browser_control

    calls = {}

    def fake_diagnostics(parameters, player=None):
        calls["parameters"] = parameters
        calls["player"] = player
        return "JERVIS DIAGNOSTIC REPORT (read-only)"

    monkeypatch.setattr(diagnostics_module, "diagnostics", fake_diagnostics)
    player = object()
    result = browser_control({"action": "debug"}, player=player)

    assert result == "JERVIS DIAGNOSTIC REPORT (read-only)"
    assert calls["parameters"] == {"mode": "browser_debug"}
    assert calls["player"] is player



def test_safe_diagnostic_text_redacts_url_and_common_secret_values():
    message = (
        "request https://user:pass@example.test/path?token=abc123 failed; "
        "api_key=key-value Authorization: Bearer bearer-value"
    )
    safe = _safe_diagnostic_text(message)

    assert "user:pass" not in safe
    assert "token=abc123" not in safe
    assert "key-value" not in safe
    assert "bearer-value" not in safe
    assert "https://example.test/path" in safe
    assert "[REDACTED]" in safe



def test_diagnostic_hints_explain_http_failures_without_claiming_a_certain_fix():
    hints = _diagnostic_hints(
        [{"kind": "http_error", "status": 429}],
        [{"failed_resources": [{"status": 503}]}],
    )
    report = "\\n".join(hints).lower()

    assert "rate-limiting" in report
    assert "http 5xx" in report
    assert "next checks" in report


def test_diagnostic_hints_are_honest_when_no_failure_is_captured():
    hints = _diagnostic_hints([], [{"failed_resources": []}])
    report = "\\n".join(hints).lower()

    assert "does not prove" in report


def test_browser_recovery_plan_respects_rate_limits():
    plan = "\\n".join(_browser_recovery_plan(
        [{"kind": "http_error", "status": 429}], [],
    )).lower()
    assert "pause repeated requests" in plan
    assert "rapid refresh loops" in plan


def test_browser_recovery_plan_does_not_bypass_certificate_security():
    plan = "\\n".join(_browser_recovery_plan(
        [{"kind": "request_failed", "error": "ERR_CERT_AUTHORITY_INVALID"}], [],
    )).lower()
    assert "certificate status" in plan
    assert "do not bypass certificate warnings" in plan


def test_browser_recovery_plan_protects_unsaved_page_work():
    plan = "\\n".join(_browser_recovery_plan([], [])).lower()
    assert "preserve unsaved page content" in plan
    assert "did not establish a safe automatic repair" in plan


def test_browser_recovery_plan_handles_server_errors_without_blind_retries():
    plan = "\\n".join(_browser_recovery_plan(
        [], [{"failed_resources": [{"status": 503, "name": "https://site.test/api"}]}],
    )).lower()
    assert "server/upstream failure" in plan
    assert "preserve form work" in plan
