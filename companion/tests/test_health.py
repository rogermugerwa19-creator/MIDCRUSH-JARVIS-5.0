import asyncio

import httpx

from jarvis_companion.main import app


def test_companion_health_endpoint_returns_expected_payload() -> None:
    async def request_health() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.get("/v1/health")

    response = asyncio.run(request_health())

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "companion": "midcrush-jarvis-companion",
    }
