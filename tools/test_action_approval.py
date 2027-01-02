"""Tests that external message sending waits for a human HUD approval."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import send_message


class MessageApprovalTests(unittest.TestCase):
    def test_message_is_queued_only_behind_confirmation(self):
        args = {
            "receiver": "Alex",
            "message_text": "The meeting is at 4 PM.",
            "platform": "WhatsApp",
        }
        with (
            patch.object(send_message, "_PYAUTOGUI", True),
            patch.object(send_message.confirm, "pending_title", return_value=""),
            patch.object(send_message.confirm, "request", return_value="[CONFIRMATION_PENDING]") as request,
            patch.object(send_message.threading, "Thread") as thread,
        ):
            result = send_message.send_message(args)
        self.assertIn("CONFIRMATION_PENDING", result)
        request.assert_called_once()
        kwargs = request.call_args.kwargs
        self.assertEqual(kwargs["title"], "Send message to Alex?")
        self.assertIn("The meeting is at 4 PM.", kwargs["detail"])
        self.assertEqual(kwargs["key"], "send_message")
        self.assertTrue(callable(kwargs["run"]))
        thread.assert_not_called()

    def test_existing_pending_confirmation_blocks_new_message(self):
        args = {
            "receiver": "Alex",
            "message_text": "Hello",
            "platform": "WhatsApp",
        }
        with (
            patch.object(send_message, "_PYAUTOGUI", True),
            patch.object(send_message.confirm, "pending_title", return_value="Restart computer"),
            patch.object(send_message.confirm, "request") as request,
            patch.object(send_message.threading, "Thread") as thread,
        ):
            result = send_message.send_message(args)
        self.assertIn("already awaiting confirmation", result)
        request.assert_not_called()
        thread.assert_not_called()


if __name__ == "__main__":
    unittest.main()
