import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from jarvis_companion.api import create_app
from jarvis_companion.desktop import OpenAppResult

TOKEN = "companion-test-token"
ORIGIN = "http://localhost:3000"


def request(
    app: Any,
    method: str,
    path: str,
    *,
    token: str | None = TOKEN,
    origin: str | None = ORIGIN,
    content_type: str | None = "application/json",
    body: str | None = None,
    host: str = "localhost",
) -> httpx.Response:
    async def perform() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        headers: dict[str, str] = {"host": host}
        if token is not None:
            headers["x-jarvis-companion-token"] = token
        if origin is not None:
            headers["origin"] = origin
        if content_type is not None:
            headers["content-type"] = content_type
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            return await client.request(method, path, headers=headers, content=body)

    return asyncio.run(perform())


def make_app(
    *,
    window_titles: list[str] | None = None,
    launch_app: Callable[[str, list[str]], OpenAppResult] | None = None,
):
    titles = window_titles if window_titles is not None else []
    return create_app(
        companion_token=TOKEN,
        dashboard_origin=ORIGIN,
        window_title_provider=lambda: titles,
        launch_app=launch_app,
    )


def test_health_remains_available_on_loopback_without_pairing_token() -> None:
    response = request(make_app(), "GET", "/v1/health", token=None, origin=None)
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "companion": "midcrush-jarvis-companion",
    }


def test_apps_endpoint_returns_fixed_catalog_and_running_state() -> None:
    response = request(make_app(window_titles=["Untitled - Notepad"]), "GET", "/v1/apps")
    assert response.status_code == 200
    assert response.json() == {
        "apps": [
            {"id": "notepad", "name": "Notepad", "running": True},
            {"id": "calculator", "name": "Calculator", "running": False},
            {"id": "browser", "name": "Default browser", "running": False},
        ]
    }


def test_apps_endpoint_requires_pairing_token() -> None:
    assert request(make_app(), "GET", "/v1/apps", token=None).status_code == 401


def test_apps_endpoint_rejects_invalid_pairing_token() -> None:
    assert request(make_app(), "GET", "/v1/apps", token="incorrect").status_code == 401


def test_apps_endpoint_rejects_cross_origin_requests() -> None:
    assert request(make_app(), "GET", "/v1/apps", origin="https://untrusted.example").status_code == 403


def test_apps_endpoint_rejects_non_loopback_host_header() -> None:
    assert request(make_app(), "GET", "/v1/apps", host="attacker.example").status_code == 400


def test_open_app_calls_only_the_allowlisted_launcher() -> None:
    calls: list[tuple[str, list[str]]] = []

    def fake_launcher(app_id: str, titles: list[str]) -> OpenAppResult:
        calls.append((app_id, titles))
        return OpenAppResult(app_id=app_id, status="started")

    app = make_app(window_titles=["Untitled - Notepad"], launch_app=fake_launcher)
    response = request(app, "POST", "/v1/apps/open", body=json.dumps({"appId": "calculator"}))

    assert response.status_code == 200
    assert response.json() == {"appId": "calculator", "status": "started"}
    assert calls == [("calculator", ["Untitled - Notepad"])]


def test_open_app_requires_a_browser_origin() -> None:
    response = request(make_app(), "POST", "/v1/apps/open", origin=None, body='{"appId":"notepad"}')
    assert response.status_code == 403


def test_open_app_rejects_cross_origin_before_launcher() -> None:
    calls: list[str] = []
    app = make_app(launch_app=lambda app_id, _titles: calls.append(app_id))
    response = request(
        app, "POST", "/v1/apps/open",
        origin="https://untrusted.example",
        body='{"appId":"notepad"}',
    )
    assert response.status_code == 403
    assert calls == []


def test_open_app_rejects_missing_pairing_token_before_launcher() -> None:
    calls: list[str] = []
    app = make_app(launch_app=lambda app_id, _titles: calls.append(app_id))
    response = request(app, "POST", "/v1/apps/open", token=None, body='{"appId":"notepad"}')
    assert response.status_code == 401
    assert calls == []


def test_open_app_rejects_non_json_content_type() -> None:
    response = request(
        make_app(), "POST", "/v1/apps/open",
        content_type="text/plain",
        body='{"appId":"notepad"}',
    )
    assert response.status_code == 415


def test_open_app_rejects_malformed_json() -> None:
    response = request(make_app(), "POST", "/v1/apps/open", body="{bad json")
    assert response.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"appId": "powershell"},
        {"appId": "../../notepad"},
        {"appId": "notepad.exe && calc.exe"},
        {"appId": "notepad", "command": "powershell.exe"},
    ],
)
def test_open_app_rejects_unknown_or_command_like_payloads(payload: dict[str, object]) -> None:
    calls: list[str] = []
    app = make_app(launch_app=lambda app_id, _titles: calls.append(app_id))
    response = request(app, "POST", "/v1/apps/open", body=json.dumps(payload))
    assert response.status_code == 422
    assert calls == []
