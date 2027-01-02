"""Personal WhatsApp Web transport through the user's already-open Chrome window.

Never starts Playwright, a JERVIS browser, or a separate browser profile. Uses
the real Windows mouse/keyboard and accessibility tree against the active Chrome
profile, preserving the user's WhatsApp login.
"""
from __future__ import annotations

import time
import unicodedata
import re

from core import outcome


def _fold(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value.casefold())


class WhatsAppTransport:
    def __init__(self):
        pass

    @staticmethod
    def _modules():
        from core import screenact, screenview
        return screenact, screenview

    def _view(self):
        screenact, screenview = self._modules()
        focused = screenact.focus_app("chrome")
        if not focused.ok:
            return None, focused.error
        time.sleep(0.25)
        view = screenview.look(budget_s=2.5, allow_ocr=True)
        if view.source == "self":
            return None, "JERVIS is still in front; Chrome could not be brought forward."
        if "chrome" not in _fold(view.app) and "chrome" not in _fold(view.title):
            return None, f"The foreground window is {view.app or view.title or 'unknown'}, not Chrome."
        if not view.elements:
            return None, (
                "Chrome is open in the user's own profile, but its WhatsApp page "
                "does not expose readable controls to Windows accessibility. "
                "No second browser was opened and nothing was sent."
            )
        return view, ""

    @staticmethod
    def _labels(view):
        return [
            (el, str(getattr(el, "label", "") or getattr(el, "name", "") or getattr(el, "value", "")).strip())
            for el in view.elements
        ]

    def _unique(self, view, wanted, *, role=None, exact=True):
        wanted_fold = _fold(wanted)
        matches = []
        for el, label in self._labels(view):
            if not label or (role and el.role != role):
                continue
            candidate = _fold(label)
            if (candidate == wanted_fold if exact else wanted_fold in candidate) and el.interactable:
                matches.append(el)
        # Deduplicate the same UIA element, not controls that merely share a name.
        by_id = {getattr(el, "eid", id(el)): el for el in matches}
        return list(by_id.values())

    def _click_unique(self, view, candidates, *, role=None):
        screenact, _ = self._modules()
        for candidate in candidates:
            hits = self._unique(view, candidate, role=role, exact=True)
            if len(hits) == 1:
                act = screenact.click(hits[0], expect_process=view.app)
                if act.ok:
                    return hits[0], ""
                return None, act.error
            if len(hits) > 1:
                return None, f"Several controls match {candidate!r}; nothing was clicked."
        return None, f"Could not find one unambiguous visible control: {', '.join(candidates)}."

    def _type_into(self, element, text, clear=True):
        screenact, _ = self._modules()
        act = screenact.type_text(str(text), target=element, clear_first=clear)
        return act.ok, act.error or ""

    def open_web(self):
        try:
            from actions.browser_control import _open_native
            result = _open_native("https://web.whatsapp.com/", "chrome")
            # Native launch is deliberately not treated as proof that WhatsApp loaded.
            return None, (
                "WhatsApp Web was handed to the user's normal Chrome profile. "
                "Check that the existing Chrome window opened it and that the "
                "account is linked. No separate JERVIS browser was created. "
                + str(result)
            )
        except Exception as exc:
            return False, f"Could not open WhatsApp in the user's Chrome profile: {exc}"

    def session_status(self):
        """Return True only when the signed-in chat interface is visible.

        Merely seeing the WhatsApp Web page or its QR-code screen is not proof
        that a personal account is linked.
        """
        view, error = self._view()
        if error:
            return None, error
        labels = [_fold(label) for _, label in self._labels(view)]
        title = _fold(getattr(view, "title", ""))
        logged_in_markers = (
            "searchorstartanewchat", "searchchats", "newchat",
            "archived", "communities", "statusupdates",
        )
        if any(marker in label for label in labels for marker in logged_in_markers):
            return True, "WhatsApp Personal is linked; the signed-in chat interface is visible."
        qr_markers = (
            "scantheqrcode", "linkwithphonenumber", "keepyourphoneconnected",
            "usewhatsapponyourphone",
        )
        if any(marker in label for label in labels for marker in qr_markers):
            return False, "WhatsApp Web is open but is not linked. Scan its QR code using your own WhatsApp phone app."
        if "whatsapp" not in title and not any("whatsapp" in label for label in labels):
            return None, "WhatsApp Web is not the active page in Chrome."
        return None, "WhatsApp Web is open, but its account-link state could not be verified from visible controls."

    def status(self):
        return self.session_status()

    def wait_for_session(self, timeout=150):
        """Open WhatsApp Web in the user's Chrome profile and wait for link state."""
        try:
            opened, detail = self.open_web()
            if opened is False:
                return False, detail
            deadline = time.monotonic() + max(0, float(timeout))
            last_detail = detail
            while True:
                linked, message = self.session_status()
                if linked is True or linked is False:
                    return linked, message
                last_detail = message or last_detail
                if time.monotonic() >= deadline:
                    return False, (
                        "WhatsApp Personal link status was not verified before the timeout. "
                        + str(last_detail)
                    )
                time.sleep(min(1.0, max(0.05, deadline - time.monotonic())))
        except Exception as exc:
            return False, f"WhatsApp Personal link check failed: {type(exc).__name__}: {exc}"

    def send_message_to(self, receiver: str, message: str, confirmed=False):
        receiver = str(receiver or "").strip()
        message = str(message or "")
        if not receiver or not message.strip():
            return False, "A recipient and a non-empty message are required."

        # Ask before any outbound message is sent. This also prevents an
        # accidental second send after an uncertain result.
        if not confirmed:
            return None, outcome.ask(
                "whatsapp_send",
                f"May I send this exact message to {receiver!r}: {message!r}?",
                recipient=receiver,
                message=message,
            )

        screenact, _ = self._modules()
        view, error = self._view()
        if error:
            return False, error

        search, error = self._click_unique(
            view,
            ["Search or start a new chat", "Search chats", "Search"],
            role="edit",
        )
        if error:
            return False, error
        ok, error = self._type_into(search, receiver, clear=True)
        if not ok:
            return False, f"Could not enter the recipient in WhatsApp search: {error}"
        time.sleep(0.8)

        view, error = self._view()
        if error:
            return False, error
        matches = self._unique(view, receiver, exact=True)
        if len(matches) != 1:
            return False, (
                f"WhatsApp did not expose exactly one result named {receiver!r} "
                f"(found {len(matches)}). No message was typed or sent."
            )
        opened = screenact.click(matches[0], expect_process=view.app)
        if not opened.ok:
            return False, f"Could not open the exact WhatsApp chat: {opened.error}"
        time.sleep(0.5)

        view, error = self._view()
        if error:
            return False, error
        header_matches = self._unique(view, receiver, exact=True)
        if len(header_matches) != 1:
            return False, (
                f"The active chat could not be verified as {receiver!r}. "
                "No message was typed or sent."
            )

        composer = None
        for el, label in self._labels(view):
            folded = _fold(label)
            if el.interactable and el.role == "edit" and (
                "typeamessage" in folded or folded == "message"
            ):
                composer = el
                break
        if composer is None:
            return False, "The message box was not identified. Nothing was typed or sent."

        ok, error = self._type_into(composer, message, clear=True)
        if not ok:
            return False, f"Could not type the message into the verified chat: {error}"

        # Verify the focused composer contains the exact requested text before
        # sending. If accessibility cannot read it back, stop rather than guess.
        view, error = self._view()
        if error:
            return False, error
        visible_message = any(
            str(getattr(el, "value", "") or getattr(el, "name", "")).strip() == message.strip()
            for el in view.elements
        )
        if not visible_message:
            return False, (
                "The message text could not be read back from the composer. "
                "It was not submitted."
            )

        sent = screenact.press("enter")
        if not sent.ok:
            return False, f"WhatsApp did not accept the send key: {sent.error}"
        time.sleep(0.8)
        after, error = self._view()
        if error:
            return None, "The send key was delivered, but the result could not be checked. Check the chat before retrying."
        if any(
            str(getattr(el, "name", "") or getattr(el, "value", "")).strip() == message.strip()
            for el in after.elements
        ):
            return True, "The exact message is visible in the active WhatsApp conversation."
        return None, (
            "The send key was delivered, but the outgoing message could not be "
            "verified. Check the chat before retrying to avoid a duplicate."
        )


_INSTANCE = None


def get():
    """Return the native active-Chrome transport; never creates a browser."""
    global _INSTANCE
    if _INSTANCE is None:
        _INSTANCE = WhatsAppTransport()
    return _INSTANCE, ""
