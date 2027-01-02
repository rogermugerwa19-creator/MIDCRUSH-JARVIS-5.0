"""Offline tests for the local Notes Vault plugin."""
import importlib.util
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("notes_vault_tested", ROOT / "plugins" / "notes_vault.py")
PLUGIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLUGIN)


def test_create_list_search_read_and_no_overwrite():
    with tempfile.TemporaryDirectory() as temp:
        old = os.environ.get("LOCALAPPDATA")
        os.environ["LOCALAPPDATA"] = temp
        try:
            first = PLUGIN.run({"operation": "create", "title": "Project Plan", "content": "Remember the keyboard improvements."})
            second = PLUGIN.run({"operation": "create", "title": "Project Plan", "content": "A second note, not an overwrite."})
            assert "Saved note" in first and "Saved note" in second
            listing = PLUGIN.run({"operation": "list"})
            assert listing.count("Project Plan") == 2
            found = PLUGIN.run({"operation": "search", "query": "keyboard"})
            assert "keyboard improvements" in found
            read = PLUGIN.run({"operation": "read", "title": "Project Plan"})
            assert "keyboard improvements" in read
            assert len(list((Path(temp) / "MIDCRUSH-JARVIS" / "notes").glob("*.md"))) == 2
        finally:
            if old is None:
                os.environ.pop("LOCALAPPDATA", None)
            else:
                os.environ["LOCALAPPDATA"] = old


def test_rejects_empty_and_oversized_note():
    assert "non-empty" in PLUGIN._create({"title": "Empty", "content": ""})
    assert "128 KB" in PLUGIN._create({"title": "Huge", "content": "x" * 130000})


if __name__ == "__main__":
    test_create_list_search_read_and_no_overwrite()
    print("PASS test_create_list_search_read_and_no_overwrite")
    test_rejects_empty_and_oversized_note()
    print("PASS test_rejects_empty_and_oversized_note")
    print("All Notes Vault tests passed.")
