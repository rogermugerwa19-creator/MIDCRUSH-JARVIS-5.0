"""Offline safety tests for the current WhatsApp Personal browser driver."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location(
    "whatsapp_core_tested", ROOT / "plugins" / "_whatsapp_core.py"
)
WA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WA)


class Element:
    def __init__(self, label, role="edit", eid=1, interactable=True):
        self.label = label
        self.role = role
        self.eid = eid
        self.interactable = interactable


class View:
    def __init__(self, elements):
        self.elements = elements


def test_send_requires_explicit_confirmation_before_desktop_access():
    transport = WA.WhatsAppTransport()
    with patch.object(transport, "_view") as view:
        sent, message = transport.send_message_to("Alex", "Hello")
    assert sent is None
    assert "status=ask" in message
    view.assert_not_called()


def test_fold_normalizes_whitespace_and_case():
    assert WA._fold("  Alex   SMITH ") == "alexsmith"


def test_recipient_matching_uses_exact_folded_labels():
    transport = WA.WhatsAppTransport()
    current = View([
        Element("Alex Smith", eid=1),
        Element("Samantha Smith", eid=2),
        Element("+256700123456", eid=3),
        Element("+256700123457", eid=4),
    ])
    assert len(transport._unique(current, "Alex Smith")) == 1
    assert len(transport._unique(current, "Sam")) == 0
    assert len(transport._unique(current, "+256 700 123456")) == 1
    assert len(transport._unique(current, "+256 700 123458")) == 0


def test_multiple_search_fields_are_not_guessed():
    transport = WA.WhatsAppTransport()
    visible = Element("Search", eid=1)
    current = View([visible, Element("Search", eid=2)])
    screenact = SimpleNamespace(click=Mock())
    with patch.object(transport, "_modules", return_value=(screenact, None)):
        selected, error = transport._click_unique(
            current, ["Search"], role="edit"
        )
    assert selected is None
    assert "Several controls match" in error
    screenact.click.assert_not_called()



def test_session_status_requires_signed_in_chat_interface():
    transport = WA.WhatsAppTransport()
    signed_in = View([Element("Search or start a new chat", eid=1)])
    qr_page = View([Element("Scan the QR code", eid=2)])
    with patch.object(transport, "_view", side_effect=[(signed_in, ""), (qr_page, "")]):
        assert transport.session_status() == (
            True, "WhatsApp Personal is linked; the signed-in chat interface is visible."
        )
        linked, message = transport.session_status()
    assert linked is False
    assert "not linked" in message


def test_wait_for_session_opens_existing_profile_and_checks_state():
    transport = WA.WhatsAppTransport()
    with patch.object(transport, "open_web", return_value=(None, "opened")) as opened, \
         patch.object(transport, "session_status", return_value=(True, "linked")) as status:
        assert transport.wait_for_session(timeout=0) == (True, "linked")
    opened.assert_called_once_with()
    status.assert_called_once_with()



def test_plugin_check_link_is_read_only_and_does_not_open_browser():
    from plugins import whatsapp_personal
    transport = SimpleNamespace(
        session_status=Mock(return_value=(True, "linked")),
        wait_for_session=Mock(side_effect=AssertionError("status must not launch or wait")),
        close=Mock(),
    )
    with patch("plugins._whatsapp_core.get", return_value=(transport, "")):
        assert whatsapp_personal.run({"operation": "check_link"}) == "linked"
    transport.session_status.assert_called_once_with()
    transport.wait_for_session.assert_not_called()
    transport.close.assert_called_once_with()


if __name__ == "__main__":
    tests = [
        test_send_requires_explicit_confirmation_before_desktop_access,
        test_fold_normalizes_whitespace_and_case,
        test_recipient_matching_uses_exact_folded_labels,
        test_multiple_search_fields_are_not_guessed,
        test_session_status_requires_signed_in_chat_interface,
        test_wait_for_session_opens_existing_profile_and_checks_state,
        test_plugin_check_link_is_read_only_and_does_not_open_browser,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print("All WhatsApp Personal safety tests passed.")
