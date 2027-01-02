"""Shared normalization for plugin settings field types.

A plugin may mark any input type as secure=True. The settings UI must treat
that value as a secret regardless of whether its visual input is text/password.
"""
from __future__ import annotations


def field_type(field: dict) -> str:
    """Return the effective field type, promoting secure fields to secret."""
    if not isinstance(field, dict):
        return "text"
    declared = str(field.get("type") or "text").strip().lower()
    if declared == "secret" or field.get("secure") is True:
        return "secret"
    return declared or "text"
