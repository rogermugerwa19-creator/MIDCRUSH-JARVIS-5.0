"""Offline tests for the Telegram Bot API plugin."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import core
SPEC = importlib.util.spec_from_file_location(
    "telegram_plugin_tested", ROOT / "plugins" / "telegram.py"
)
TG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TG)


class Response:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data

    def raise_for_status(self):
        return None


def test_send_requires_human_confirmation(monkeypatch=None):
    fake_confirm = types.ModuleType("core.confirm")
    captured = {}

    def request(**kwargs):
        captured.update(kwargs)
        return "confirmation pending"

    fake_confirm.pending_title = lambda: ""
    fake_confirm.request = request
    missing = object()
    old = getattr(core, "confirm", missing)
    core.confirm = fake_confirm
    try:
        result = TG._send_after_confirmation("12345", "Hello there")
    finally:
        if old is missing:
            del core.confirm
        else:
            core.confirm = old
    assert result == "confirmation pending"
    assert captured["title"] == "Send Telegram bot message to chat 12345?"
    assert "Hello there" in captured["detail"]
    assert callable(captured["run"])


def test_invalid_message_is_rejected_before_confirmation():
    fake_confirm = types.ModuleType("core.confirm")
    fake_confirm.pending_title = lambda: ""
    fake_confirm.request = lambda **kwargs: (_ for _ in ()).throw(AssertionError("confirmation should not be requested"))
    missing = object()
    old = getattr(core, "confirm", missing)
    core.confirm = fake_confirm
    try:
        result = TG._send_after_confirmation("12345", "")
    finally:
        if old is missing:
            del core.confirm
        else:
            core.confirm = old
    assert "1 to 4096" in result


def test_connect_validates_before_saving_token():
    fake_secure = types.ModuleType("plugins._secure_store")
    saved = []
    fake_secure.load_secret = lambda name: None
    fake_secure.save_secret = lambda name, token: saved.append((name, token))
    old_secure = sys.modules.get("plugins._secure_store")
    old_post = TG.requests.post
    TG.requests.post = lambda *args, **kwargs: Response({
        "ok": True, "result": {"username": "test_helper", "id": 9}
    })
    sys.modules["plugins._secure_store"] = fake_secure
    try:
        ok, message = TG._connect({"bot_token": "fake-token"})
    finally:
        TG.requests.post = old_post
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert ok
    assert "@test_helper" in message
    assert saved == [("telegram_bot_token", "fake-token")]



def test_updates_advance_and_persist_cursor_to_prevent_duplicate_messages():
    calls, saved = [], []
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: None
    secure.save_secret = lambda name, value: saved.append((name, value))
    old_secure = sys.modules.get("plugins._secure_store")
    old_api = TG._api
    rows = [
        {"update_id": 40, "message": {"chat": {"id": 123}, "from": {"username": "student"}, "text": "First"}},
        {"update_id": 41, "message": {"chat": {"id": 456}, "from": {"first_name": "Alex"}, "text": "Second"}},
    ]
    TG._api = lambda method, payload=None: calls.append((method, payload)) or rows
    sys.modules["plugins._secure_store"] = secure
    try:
        result = TG._updates(10)
    finally:
        TG._api = old_api
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert "First" in result and "Second" in result
    assert calls[0][0] == "getUpdates"
    assert "offset" not in calls[0][1]
    assert saved == [("telegram_update_offset", "42")]


def test_updates_reuse_saved_cursor_and_do_not_advance_when_empty():
    calls, saved = [], []
    secure = types.ModuleType("plugins._secure_store")
    secure.load_secret = lambda name: "52" if name == "telegram_update_offset" else None
    secure.save_secret = lambda name, value: saved.append((name, value))
    old_secure = sys.modules.get("plugins._secure_store")
    old_api = TG._api
    TG._api = lambda method, payload=None: calls.append((method, payload)) or []
    sys.modules["plugins._secure_store"] = secure
    try:
        result = TG._updates(5)
    finally:
        TG._api = old_api
        if old_secure is None:
            sys.modules.pop("plugins._secure_store", None)
        else:
            sys.modules["plugins._secure_store"] = old_secure
    assert "No new Telegram bot updates" in result
    assert calls[0][1]["offset"] == 52
    assert saved == []


if __name__ == "__main__":
    test_send_requires_human_confirmation()
    print("PASS test_send_requires_human_confirmation")
    test_invalid_message_is_rejected_before_confirmation()
    print("PASS test_invalid_message_is_rejected_before_confirmation")
    test_connect_validates_before_saving_token()
    test_updates_advance_and_persist_cursor_to_prevent_duplicate_messages()
    print("PASS test_updates_advance_and_persist_cursor_to_prevent_duplicate_messages")
    test_updates_reuse_saved_cursor_and_do_not_advance_when_empty()
    print("PASS test_updates_reuse_saved_cursor_and_do_not_advance_when_empty")
    print("PASS test_connect_validates_before_saving_token")
    print("All Telegram plugin tests passed.")
