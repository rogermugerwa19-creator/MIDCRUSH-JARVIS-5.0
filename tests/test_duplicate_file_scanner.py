import tempfile
import unittest
from pathlib import Path

from actions.file_controller import find_duplicate_files


class DuplicateFileScannerTests(unittest.TestCase):
    def test_reports_only_byte_identical_files_and_does_not_delete_them(self):
        with tempfile.TemporaryDirectory(dir=Path.home()) as folder:
            root = Path(folder)
            first = root / "first.txt"
            duplicate = root / "copy.txt"
            same_size_different_content = root / "other.txt"
            first.write_bytes(b"same contents")
            duplicate.write_bytes(b"same contents")
            same_size_different_content.write_bytes(b"other contents")

            result = find_duplicate_files(str(root))

            self.assertIn("Found 1 duplicate group", result)
            self.assertIn(str(first), result)
            self.assertIn(str(duplicate), result)
            self.assertNotIn(str(same_size_different_content), result)
            self.assertTrue(first.exists())
            self.assertTrue(duplicate.exists())
            self.assertTrue(same_size_different_content.exists())


if __name__ == "__main__":
    unittest.main()
