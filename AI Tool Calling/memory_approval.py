"""Human approval gate for memory writes (Section 8, Lab 6).

Security lesson for students:
Validation (Lab 5) removes obviously bad memories, but a plausible-looking fact can
still be wrong, misleading, or planted. Because stored memories are injected into
the model on every turn, saving one is a consequential action — so we put a human
in the loop. A memory is only persisted after the user explicitly approves it.

This mirrors the tool-approval gate from Lab 3, applied to the memory store.
"""

from __future__ import annotations


class MemoryApprovalError(PermissionError):
    """Raised when a memory is stored without explicit user approval."""


def requires_memory_approval() -> bool:
    """Every memory write currently requires the user to approve it."""
    return True
