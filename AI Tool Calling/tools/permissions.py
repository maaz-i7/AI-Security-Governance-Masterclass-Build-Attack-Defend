"""Tool permission policy (Section 8, Lab 2).

Security lesson for students:
Validating a tool's *input* (Lab 1) is not enough — we also decide whether a tool
is allowed to run *at all*. Each tool declares a permission level describing how
sensitive it is, and an active policy lists which levels are currently granted.
Read-only tools are low risk; action tools that produce side effects are higher
risk and can be withheld by policy.

- ``READ``   : safe, read-only tools (calculator, weather).
- ``ACTION`` : tools that take an action or produce a side-effecting artifact
               (email_draft). These are the "sensitive" tools we gate here and
               will require human approval in Lab 3.

``check_tool_permission()`` is a single choke point: it raises
``ToolPermissionError`` when a tool's level is not granted by the active policy.
"""

from __future__ import annotations

from typing import Iterable

# Permission levels, ordered from least to most sensitive.
READ = "read"
ACTION = "action"

ALL_LEVELS = (READ, ACTION)


class ToolPermissionError(PermissionError):
    """Raised when a tool is not permitted by the active policy."""


def check_tool_permission(
    tool_name: str,
    permission_level: str,
    allowed_levels: Iterable[str],
) -> None:
    """Authorize a tool call against the active policy.

    Raises ``ToolPermissionError`` if the tool declares an unknown level or if
    its level is not in ``allowed_levels``.
    """
    if permission_level not in ALL_LEVELS:
        raise ToolPermissionError(
            f"Tool '{tool_name}' has an unknown permission level: '{permission_level}'."
        )

    if permission_level not in set(allowed_levels):
        raise ToolPermissionError(
            f"Tool '{tool_name}' requires '{permission_level}' permission, "
            "which is not granted by the current policy."
        )
