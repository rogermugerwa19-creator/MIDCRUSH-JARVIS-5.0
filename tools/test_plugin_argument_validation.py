"""Plugin dispatch must validate model arguments before invoking connectors."""
from unittest.mock import patch

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.plugin_loader import PluginRecord, PluginRegistry


def _registry(handler):
    record = PluginRecord(
        name="sample_plugin",
        description="Test connector",
        parameters={
            "type": "OBJECT",
            "properties": {"count": {"type": "INTEGER"}},
            "required": ["count"],
        },
        run=handler,
        valid=True,
    )
    return PluginRegistry({"sample_plugin": record}, logger=lambda _message: None)


def test_plugin_dispatch_rejects_wrong_argument_type_before_call():
    called = []
    registry = _registry(lambda parameters: called.append(parameters) or "ran")
    with patch("core.plugin_loader.get_plugin_enabled", return_value=True):
        result = registry.run("sample_plugin", {"count": "five"})
    assert "Invalid arguments for plugin" in result
    assert "count must be integer" in result
    assert called == []


def test_plugin_dispatch_rejects_missing_required_argument():
    called = []
    registry = _registry(lambda parameters: called.append(parameters) or "ran")
    with patch("core.plugin_loader.get_plugin_enabled", return_value=True):
        result = registry.run("sample_plugin", {})
    assert "arguments.count is required" in result
    assert called == []


def test_plugin_dispatch_runs_valid_arguments():
    registry = _registry(lambda parameters: f"count={parameters['count']}")
    with patch("core.plugin_loader.get_plugin_enabled", return_value=True):
        result = registry.run("sample_plugin", {"count": 5})
    assert result == "count=5"


if __name__ == "__main__":
    tests = [
        test_plugin_dispatch_rejects_wrong_argument_type_before_call,
        test_plugin_dispatch_rejects_missing_required_argument,
        test_plugin_dispatch_runs_valid_arguments,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"All {len(tests)} plugin argument validation tests passed.")
