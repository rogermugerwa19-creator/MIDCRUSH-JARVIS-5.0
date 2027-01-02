"""Regression tests for model-supplied action argument validation."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.action_loader import ActionRecord, ActionRegistry, validate_arguments


class ArgumentValidationTests(unittest.TestCase):
    def setUp(self):
        self.schema = {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING", "enum": ["open", "close"]},
                "count": {"type": "INTEGER", "minimum": 1, "maximum": 5},
                "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
            },
            "required": ["action"],
        }

    def test_valid_arguments_pass(self):
        self.assertEqual(
            validate_arguments(self.schema, {
                "action": "open", "count": 3, "tags": ["one", "two"]
            }),
            "",
        )

    def test_non_object_arguments_are_rejected(self):
        self.assertIn("must be an object", validate_arguments(self.schema, ["open"]))

    def test_required_argument_is_enforced(self):
        self.assertIn(".action is required", validate_arguments(self.schema, {}))

    def test_enum_is_enforced(self):
        self.assertIn("one of", validate_arguments(self.schema, {"action": "delete"}))

    def test_integer_type_and_bounds_are_enforced(self):
        self.assertIn("must be integer", validate_arguments(
            self.schema, {"action": "open", "count": True}
        ))
        self.assertIn("at most 5", validate_arguments(
            self.schema, {"action": "open", "count": 6}
        ))

    def test_nested_array_items_are_validated(self):
        self.assertIn("must be string", validate_arguments(
            self.schema, {"action": "open", "tags": ["ok", 7]}
        ))

    def test_unknown_keys_remain_compatible_by_default(self):
        self.assertEqual(
            validate_arguments(self.schema, {"action": "open", "legacy_option": True}),
            "",
        )

    def test_explicit_additional_properties_false_rejects_unknown_keys(self):
        schema = dict(self.schema, additionalProperties=False)
        self.assertIn("not an allowed argument", validate_arguments(
            schema, {"action": "open", "unexpected": True}
        ))

    def test_invalid_arguments_never_reach_handler(self):
        called = []
        record = ActionRecord(
            name="sample",
            parameters=self.schema,
            handler=lambda parameters: called.append(parameters) or "ran",
            valid=True,
        )
        registry = ActionRegistry({"sample": record}, lambda _message: None)
        result = registry.run("sample", {"action": "delete"})
        self.assertIn("Invalid arguments", result)
        self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
