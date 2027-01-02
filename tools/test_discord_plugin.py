"""Offline tests for the Discord bot connector."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import core
SPEC = importlib.util.spec_from_file_location(
    "discord_plugin_tested", ROOT / "plugins" / "discord.py"
)
DC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DC)


def test_send_requires_hud_confirmation():
    fake_confirm = types.ModuleType("core.confirm")
    captured = {}
    fake_confirm.pending_title = lambda: ""
    fake_confirm.request = lambda **kwargs: (
        captured.update(kwargs) or "confirmation pending"
    )
    missing = object()
    old = getattr(core, "confirm", missing)
    core.confirm = fake_confirm
    try:
        result = DC._send_after_confirmation("1234567890", "Hello server")
    finally:
        if old is missing:
            del core.confirm
        else:
            core.confirm = old
    assert result == "confirmation pending"
    assert "Hello server" in captured["detail"]
    assert callable(captured["run"])


def test_invalid_channel_id_is_rejected():
    try:
        DC._identifier("not-a-number", "channel")
    except ValueError as exc:
        assert "channel ID" in str(exc)
    else:
        raise AssertionError("Invalid channel ID was accepted")


def test_read_operations_are_bounded():
    assert DC._identifier("123456789012345678", "server") == "123456789012345678"
    for invalid in ("", "-123", "1" * 25, "123 456"):
        try:
            DC._identifier(invalid, "server")
        except ValueError:
            continue
        raise AssertionError(f"Invalid ID accepted: {invalid!r}")


def test_token_field_is_secure():
    field = DC.PLUGIN_SETTINGS["fields"][0]
    assert field["key"] == "bot_token"
    assert field["secure"] is True


if __name__ == "__main__":
    test_send_requires_hud_confirmation()
    print("PASS test_send_requires_hud_confirmation")
    test_invalid_channel_id_is_rejected()
    print("PASS test_invalid_channel_id_is_rejected")
    test_read_operations_are_bounded()
    print("PASS test_read_operations_are_bounded")
    test_token_field_is_secure()
    print("PASS test_token_field_is_secure")
    print("All Discord connector tests passed.")
