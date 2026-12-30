"""Entry point for the Windows companion."""

import uvicorn

from jarvis_companion.api import create_app

app = create_app()


def main() -> None:
    """Run the companion on loopback only."""

    uvicorn.run(
        "jarvis_companion.main:app",
        host="127.0.0.1",
        port=8765,
        reload=False,
    )


if __name__ == "__main__":
    main()
