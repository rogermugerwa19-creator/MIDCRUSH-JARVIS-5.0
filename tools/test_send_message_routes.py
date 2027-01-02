"""Regression tests for the dedicated WhatsApp sender dependency gate."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location(
    "send_message_tested", ROOT / "actions" / "send_message.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_whatsapp_personal_does_not_require_pyautogui():
    original_available = MODULE._PYAUTOGUI
    original_pending = MODULE.confirm.pending_title
    original_request = MODULE.confirm.request
    MODULE._PYAUTOGUI = False
    MODULE.confirm.pending_title = lambda: False
    MODULE.confirm.request = lambda **kwargs: "confirmation requested"
    try:
        result = MODULE.send_message({
            "receiver": "Alex", "message_text": "Hello", "platform": "WhatsApp Personal"
        })
    finally:
        MODULE._PYAUTOGUI = original_available
        MODULE.confirm.pending_title = original_pending
        MODULE.confirm.request = original_request
    assert result == "confirmation requested"


def test_signal_desktop_sender_still_requires_pyautogui():
    original_available = MODULE._PYAUTOGUI
    MODULE._PYAUTOGUI = False
    try:
        result = MODULE.send_message({
            "receiver": "Alex", "message_text": "Hello", "platform": "Signal"
        })
    finally:
        MODULE._PYAUTOGUI = original_available
    assert "PyAutoGUI is not installed" in result


if __name__ == "__main__":
    test_whatsapp_personal_does_not_require_pyautogui()
    print("PASS test_whatsapp_personal_does_not_require_pyautogui")
    test_signal_desktop_sender_still_requires_pyautogui()
    print("PASS test_signal_desktop_sender_still_requires_pyautogui")
    print("All messaging dependency-gate tests passed.")
