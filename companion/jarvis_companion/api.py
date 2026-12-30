"""HTTP API for the local JARVIS companion."""

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Create the companion API application."""

    app = FastAPI(
        title="MIDCRUSH JARVIS Companion",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/v1/health")
    async def health() -> dict[str, str]:
        return {
            "status": "ok",
            "companion": "midcrush-jarvis-companion",
        }

    return app
