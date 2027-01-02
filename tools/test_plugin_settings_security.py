"""Regression tests for secure plugin settings field handling."""
from core.plugin_settings import field_type


def test_secure_password_is_promoted_to_secret():
    assert field_type({"type": "password", "secure": True}) == "secret"


def test_secure_text_is_promoted_to_secret():
    assert field_type({"type": "text", "secure": True}) == "secret"


def test_non_secure_password_keeps_password_type():
    assert field_type({"type": "password"}) == "password"


def test_secret_type_remains_secret():
    assert field_type({"type": "secret"}) == "secret"


def test_missing_field_defaults_to_text():
    assert field_type({}) == "text"


if __name__ == "__main__":
    for test in (
        test_secure_password_is_promoted_to_secret,
        test_secure_text_is_promoted_to_secret,
        test_non_secure_password_keeps_password_type,
        test_secret_type_remains_secret,
        test_missing_field_defaults_to_text,
    ):
        test()
    print("All plugin settings security tests passed.")
