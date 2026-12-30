"""Authenticated HTTP API for the local JARVIS Windows companion."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterable

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import ValidationError

from jarvis_companion.app_catalog import list_supported_apps
from jarvis_companion.desktop import OpenAppResult, get_running_window_titles, open_allowlisted_app
from jarvis_companion.pairing import ENV_TOKEN_NAME
from jarvis_companion.schemas import OpenAppRequest
from jarvis_companion.security import (
    COMPANION_TOKEN_HEADER,
    require_allowed_origin,
    require_companion_token,
    require_json_content_type,
    require_loopback_host,
)

MAX_REQUEST_BYTES = 2_048

WindowTitleProvider = Callable[[], Iterable[str]]
AppLauncher = Callable[[str, list[str]], OpenAppResult]


def create_app(
    *,
    companion_token: str | None = None,
    dashboard_origin: str | None = None,
    window_title_provider: WindowTitleProvider | None = None,
    launch_app: AppLauncher | None = None,
) -> FastAPI:
    """Create the companion API with explicit pairing and injectable OS adapters."""

    allowed_origin = (
        dashboard_origin
        or os.getenv("JARVIS_DASHBOARD_ORIGIN")
        or "http://localhost:3000"
    ).strip()
    configured_token = (
        companion_token
        if companion_token is not None
        else os.getenv(ENV_TOKEN_NAME, "")
    )

    app = FastAPI(
        title="MIDCRUSH JARVIS Companion",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.companion_token = configured_token
    app.state.dashboard_origin = allowed_origin

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[allowed_origin],
        allow_methods=["GET", "POST"],
        allow_headers=["content-type", COMPANION_TOKEN_HEADER],
        allow_credentials=False,
        max_age=600,
    )
    # Added last so Host validation wraps even CORS preflight handling.
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost"],
    )

    def authorize(request: Request, *, require_origin: bool) -> None:
        require_loopback_host(request.headers.get("host"))
        require_allowed_origin(
            request.headers.get("origin"),
            request.app.state.dashboard_origin,
            require_origin=require_origin,
        )
        require_companion_token(
            request.headers.get(COMPANION_TOKEN_HEADER),
            request.app.state.companion_token,
        )

    def get_window_titles() -> list[str]:
        provider = window_title_provider or get_running_window_titles
        try:
            return [title for title in provider() if isinstance(title, str)]
        except RuntimeError as exc:
            raise HTTPException(
                status_code=503,
                detail="Windows app discovery is unavailable.",
            ) from exc

    def launch(app_id: str, titles: list[str]) -> OpenAppResult:
        launcher = launch_app or (
            lambda selected_id, current_titles: open_allowlisted_app(
                selected_id,
                window_titles=current_titles,
            )
        )
        try:
            return launcher(app_id, titles)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Unsupported application ID.") from exc
        except RuntimeError as exc:
            raise HTTPException(
                status_code=503,
                detail="The selected application could not be opened.",
            ) from exc

    @app.get("/v1/health")
    async def health() -> dict[str, str]:
        return {
            "status": "ok",
            "companion": "midcrush-jarvis-companion",
        }

    @app.get("/v1/apps")
    async def apps(request: Request) -> dict[str, list[dict[str, object]]]:
        authorize(request, require_origin=False)
        return {"apps": list_supported_apps(get_window_titles())}

    @app.post("/v1/apps/open")
    async def open_app(request: Request) -> dict[str, str]:
        authorize(request, require_origin=True)
        require_json_content_type(request.headers.get("content-type"))

        raw_body = await request.body()
        if len(raw_body) > MAX_REQUEST_BYTES:
            raise HTTPException(status_code=413, detail="Request body is too large.")

        try:
            payload = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise HTTPException(status_code=400, detail="Request body must be valid JSON.") from exc

        try:
            parsed = OpenAppRequest.model_validate(payload)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail="Unsupported application request.") from exc

        result = launch(parsed.appId, get_window_titles())
        return {"appId": result.app_id, "status": result.status}

    return app
