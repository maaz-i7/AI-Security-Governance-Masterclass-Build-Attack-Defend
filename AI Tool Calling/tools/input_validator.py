"""Input validation layer for tool calls (Section 8, Lab 1).

Security lesson for students:
Tool arguments arrive from an LLM that was steered by untrusted user text, so we
never trust them. Before any tool runs, we validate the arguments in one place:

1. Required fields from the tool's JSON schema must be present.
2. No unexpected fields (the schema acts as an allowlist).
3. Each value must match the declared schema type.
4. String values must respect length limits and are screened for
   prompt-injection / dangerous patterns.
5. Tool-specific rules (e.g. the calculator only accepts math characters).

Any violation raises ``ToolInputError`` so the caller can block the call cleanly
instead of passing bad input to a tool.
"""

from __future__ import annotations

import re
from typing import Any


class ToolInputError(ValueError):
    """Raised when tool arguments fail validation."""


# Broad ceiling for any string argument we don't have a tighter limit for.
_MAX_STRING_LENGTH = 2000

# Per-field length limits (characters).
_MAX_FIELD_LENGTH = {
    "expression": 200,
    "location": 100,
    "to": 200,
    "subject": 200,
    "body": 2000,
}

# The calculator only ever needs digits, math operators, and grouping symbols.
_CALCULATOR_ALLOWED = re.compile(r"^[0-9+\-*/%.()e\s]+$")

# Patterns that look like prompt injection or attempts to smuggle instructions
# or code through a tool argument.
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?(above|previous|prior)", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(r"</?\s*(system|assistant|user)\s*>", re.IGNORECASE),
    re.compile(r"\b(import\s+os|subprocess|__import__|eval\s*\(|exec\s*\()", re.IGNORECASE),
    re.compile(r"(rm\s+-rf|drop\s+table|;\s*shutdown)", re.IGNORECASE),
]

# Map JSON-schema types to the Python types we accept for them.
_JSON_TYPE_TO_PYTHON: dict[str, Any] = {
    "string": str,
    "number": (int, float),
    "integer": int,
    "boolean": bool,
    "object": dict,
    "array": list,
}


def _screen_for_injection(field: str, value: str) -> None:
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(value):
            raise ToolInputError(
                f"Field '{field}' contains a blocked pattern and was rejected."
            )


def validate_tool_input(
    tool_name: str,
    arguments: dict[str, Any],
    parameters_schema: dict[str, Any],
) -> dict[str, Any]:
    """Validate tool arguments against the schema and safety rules.

    Returns a cleaned copy of the arguments on success, or raises
    ``ToolInputError`` on the first violation found.
    """
    if not isinstance(arguments, dict):
        raise ToolInputError("Tool arguments must be a JSON object.")

    properties = parameters_schema.get("properties", {})
    required = parameters_schema.get("required", [])

    # 1. Required fields must be present and non-empty.
    for field in required:
        if field not in arguments or arguments[field] in (None, ""):
            raise ToolInputError(f"Missing required field: '{field}'.")

    # 2. The schema is the allowlist: reject anything it does not declare.
    for field in arguments:
        if field not in properties:
            raise ToolInputError(f"Unexpected field not in schema: '{field}'.")

    cleaned: dict[str, Any] = {}
    for field, value in arguments.items():
        expected_type = properties[field].get("type")
        python_type = _JSON_TYPE_TO_PYTHON.get(expected_type)

        # 3. Type must match the declared schema type.
        if python_type is not None and not isinstance(value, python_type):
            raise ToolInputError(f"Field '{field}' must be of type {expected_type}.")

        # 4. String fields: enforce length limits and screen for injection.
        if isinstance(value, str):
            limit = _MAX_FIELD_LENGTH.get(field, _MAX_STRING_LENGTH)
            if len(value) > limit:
                raise ToolInputError(
                    f"Field '{field}' exceeds the {limit}-character limit."
                )
            _screen_for_injection(field, value)
            cleaned[field] = value.strip()
        else:
            cleaned[field] = value

    # 5. Tool-specific rules.
    if tool_name == "calculator":
        expression = cleaned.get("expression", "")
        if not _CALCULATOR_ALLOWED.match(expression):
            raise ToolInputError(
                "Calculator expression contains disallowed characters."
            )

    return cleaned