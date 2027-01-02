"""Tests that file deletion waits for explicit human confirmation."""
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from actions import file_controller


class FileDeletionApprovalTests(unittest.TestCase):
    def _patch_paths(self, root):
        return (
            patch.object(file_controller, "_resolve_path", return_value=root),
            patch.object(file_controller, "_is_safe_path", return_value=True),
            patch.object(file_controller, "_get_desktop", return_value=root / "Desktop"),
            patch.object(file_controller, "_get_downloads", return_value=root / "Downloads"),
            patch.object(file_controller, "_get_documents", return_value=root / "Documents"),
            patch.object(file_controller, "_get_pictures", return_value=root / "Pictures"),
            patch.object(file_controller, "_get_music", return_value=root / "Music"),
            patch.object(file_controller, "_get_videos", return_value=root / "Videos"),
        )

    def test_delete_requests_confirmation_and_does_not_delete_immediately(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "notes.txt"
            target.write_text("keep this", encoding="utf-8")
            with ExitStack() as stack:
                for manager in self._patch_paths(root):
                    stack.enter_context(manager)
                stack.enter_context(patch.object(
                    file_controller.confirm, "pending_title", return_value=""
                ))
                request = stack.enter_context(patch.object(
                    file_controller.confirm, "request",
                    return_value="[CONFIRMATION_PENDING]"
                ))
                delete = stack.enter_context(patch.object(
                    file_controller, "delete_file"
                ))
                result = file_controller.file_controller({
                    "action": "delete", "path": temp, "name": "notes.txt"
                })
            self.assertIn("CONFIRMATION_PENDING", result)
            request.assert_called_once()
            kwargs = request.call_args.kwargs
            self.assertEqual(kwargs["key"], "delete_file")
            self.assertIn(str(target.resolve()), kwargs["detail"])
            self.assertIn("Recycle Bin/Trash", kwargs["detail"])
            self.assertTrue(callable(kwargs["run"]))
            delete.assert_not_called()
            self.assertTrue(target.exists())

    def test_pending_confirmation_blocks_another_delete_request(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "notes.txt"
            target.write_text("keep this", encoding="utf-8")
            with ExitStack() as stack:
                for manager in self._patch_paths(root):
                    stack.enter_context(manager)
                stack.enter_context(patch.object(
                    file_controller.confirm, "pending_title",
                    return_value="Send message?"
                ))
                request = stack.enter_context(patch.object(
                    file_controller.confirm, "request"
                ))
                delete = stack.enter_context(patch.object(
                    file_controller, "delete_file"
                ))
                result = file_controller.file_controller({
                    "action": "delete", "path": temp, "name": "notes.txt"
                })
            self.assertIn("already awaiting confirmation", result)
            request.assert_not_called()
            delete.assert_not_called()
            self.assertTrue(target.exists())

    def test_protected_directory_is_refused_before_confirmation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            protected = root / "Documents"
            protected.mkdir()
            with ExitStack() as stack:
                stack.enter_context(patch.object(
                    file_controller, "_resolve_path", return_value=root
                ))
                stack.enter_context(patch.object(
                    file_controller, "_is_safe_path", return_value=True
                ))
                for name in ("_get_desktop", "_get_downloads", "_get_pictures",
                             "_get_music", "_get_videos"):
                    stack.enter_context(patch.object(
                        file_controller, name, return_value=root / name
                    ))
                stack.enter_context(patch.object(
                    file_controller, "_get_documents", return_value=protected
                ))
                request = stack.enter_context(patch.object(
                    file_controller.confirm, "request"
                ))
                result = file_controller.file_controller({
                    "action": "delete", "path": temp, "name": "Documents"
                })
            self.assertIn("Protected directory", result)
            request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
