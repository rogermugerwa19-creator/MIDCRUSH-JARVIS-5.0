"""Security regression tests for the background task public-page fetcher."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from core.tasks import web


def test_fetch_session_does_not_trust_ambient_proxy_variables():
    session = web._public_fetch_session()
    try:
        assert session.trust_env is False
    finally:
        session.close()


def test_url_policy_rejects_local_and_link_local_addresses():
    for address in (
        "http://127.0.0.1:8765/",
        "http://10.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]:8080/",
    ):
        try:
            web.check_url(address)
        except web.Refused:
            continue
        raise AssertionError(f"local address was accepted: {address}")


if __name__ == "__main__":
    test_fetch_session_does_not_trust_ambient_proxy_variables()
    test_url_policy_rejects_local_and_link_local_addresses()
    print("All task web security tests passed.")
