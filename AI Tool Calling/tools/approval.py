"""Human approval gate for sensitive actions (Section 8, Lab 3).

Security lesson for students:
Validating input (Lab 1) and restricting which tools may run (Lab 2) still let an
approved-by-policy ACTION tool fire on its own. For genuinely sensitive actions we
want a human in the loop: the tool is proposed, a person reviews it, and only an
explicit approval lets it execute.

This module names which permission levels require that sign-off. The registry
enforces it — a sensitive tool cannot run unless the caller passes an explicit
``approved=True``, no matter how it was reached.
"""

from __future__ import annotations

from tools.permissions import ACTION

# Permission levels that may not run without explicit human approval.
_REQUIRES_APPROVAL = {ACTION}


class ToolApprovalError(PermissionError):
    """Raised when a sensitive tool is executed without human approval."""


def requires_approval(permission_level: str) -> bool:
    """Return True if a tool at this permission level needs human sign-off."""
    return permission_level in _REQUIRES_APPROVAL
