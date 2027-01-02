"""Regression tests for encrypted Gemini API-key settings and legacy migration."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import secretstore
from memory import config_manager


def test_legacy_plaintext_key_migrates_and_all_writes_are_protected():
    old_dir, old_file = config_manager.CONFIG_DIR, config_manager.CONFIG_FILE
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        config_manager.CONFIG_DIR = root
        config_manager.CONFIG_FILE = root / "api_keys.json"
        config_manager.CONFIG_FILE.write_text(
            json.dumps({"gemini_api_key": "legacy-secret", "assistant_name": "JARVIS"}),
            encoding="utf-8",
        )

        def is_protected(value):
            return isinstance(value, str) and value.startswith("enc:")

        def protect(value, name):
            assert name == "gemini_api_key"
            return value if is_protected(value) else "enc:" + value

        def reveal(value, name):
            assert name == "gemini_api_key"
            return value[4:] if is_protected(value) else value

        try:
            with (
                patch.object(secretstore, "available", return_value=True),
                patch.object(secretstore, "is_protected", side_effect=is_protected),
                patch.object(secretstore, "protect", side_effect=protect),
                patch.object(secretstore, "reveal", side_effect=reveal),
            ):
                loaded = config_manager.load_api_keys()
                assert loaded["gemini_api_key"] == "legacy-secret"
                saved = json.loads(config_manager.CONFIG_FILE.read_text(encoding="utf-8"))
                assert saved["gemini_api_key"] == "enc:legacy-secret"

                config_manager.save_api_keys("new-secret")
                saved = json.loads(config_manager.CONFIG_FILE.read_text(encoding="utf-8"))
                assert saved["gemini_api_key"] == "enc:new-secret"
                assert config_manager.get_gemini_key() == "new-secret"

                config_manager._patch_config(gemini_api_key="cloud-sync-secret")
                saved = json.loads(config_manager.CONFIG_FILE.read_text(encoding="utf-8"))
                assert saved["gemini_api_key"] == "enc:cloud-sync-secret"
                assert config_manager.get_gemini_key() == "cloud-sync-secret"
        finally:
            config_manager.CONFIG_DIR, config_manager.CONFIG_FILE = old_dir, old_file


if __name__ == "__main__":
    test_legacy_plaintext_key_migrates_and_all_writes_are_protected()
    print("Gemini key protection and migration tests passed.")
