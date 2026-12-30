"""Entry point for the Windows companion service."""

import uvicorn

from jarvis_companion.api import create_app
from jarvis_companion.pairing import get_or_create_pairing_token

app = create_app()


def main() -> None:
    """Run on loopback and display a newly generated pairing token once."""

    pairing = get_or_create_pairing_token()
    app.state.companion_token = pairing.token
    if pairing.created:
        print("\nMIDCRUSH JARVIS companion pairing token (shown once):")
        print(pairing.token)
        print("Enter this token in JARVIS Settings. Do not share it.\n")

    uvicorn.run(app, host="127.0.0.1", port=8765, reload=False)


if __name__ == "__main__":
    main()
