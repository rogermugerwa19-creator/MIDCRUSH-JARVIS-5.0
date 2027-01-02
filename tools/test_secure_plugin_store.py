"""Offline tests for the Windows DPAPI plugin secret-store wrapper."""
import importlib.util
import os
import sys
import types
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "secure_store_tested", ROOT / "plugins" / "_secure_store.py"
)
STORE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STORE)


def test_save_load_delete_roundtrip():
    with TemporaryDirectory() as tmp:
        old_local = os.environ.get("LOCALAPPDATA")
        os.environ["LOCALAPPDATA"] = tmp
        fake = types.ModuleType("win32crypt")
        fake.CryptProtectData = lambda raw, *args: (None, b"encrypted:" + raw)
        fake.CryptUnprotectData = lambda raw, *args: (
            None, raw.removeprefix(b"encrypted:")
        )
        old_module = sys.modules.get("win32crypt")
        sys.modules["win32crypt"] = fake
        try:
            STORE.save_secret("test_secret", "sample-token-value")
            path = Path(tmp) / "MIDCRUSH-JARVIS" / "credentials" / "test_secret.dpapi"
            assert path.exists()
            assert path.read_bytes() != b"sample-token-value"
            assert STORE.load_secret("test_secret") == "sample-token-value"
            assert STORE.delete_secret("test_secret") is True
            assert STORE.load_secret("test_secret") is None
        finally:
            if old_local is None:
                os.environ.pop("LOCALAPPDATA", None)
            else:
                os.environ["LOCALAPPDATA"] = old_local
            if old_module is None:
                sys.modules.pop("win32crypt", None)
            else:
                sys.modules["win32crypt"] = old_module


def test_secret_names_are_restricted():
    for name in ("../bad", "bad/name", "", "a" * 65):
        try:
            STORE._path(name)
        except ValueError:
            continue
        raise AssertionError(f"Unsafe secret name accepted: {name!r}")


if __name__ == "__main__":
    test_save_load_delete_roundtrip()
    print("PASS test_save_load_delete_roundtrip")
    test_secret_names_are_restricted()
    print("PASS test_secret_names_are_restricted")
    print("All secure-store tests passed.")
