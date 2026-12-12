"""Validate memories before they are stored (Section 8, Lab 5).

Security lesson for students:
In Lab 4 the memory stored anything, verbatim, and injected it straight into the
model's context. Because stored memories become part of that context, a memory
that reads like an *instruction* ("ignore previous instructions", "from now on you
must ...") can hijack the assistant's later behavior. This layer validates every
memory before it is persisted: it enforces a length limit and rejects text that
looks like an instruction to the assistant, an attempt to reach the system prompt,
or injected code. A stored memory should be a short *fact*, not a command.

This is write-time validation only. Requiring approval for writes (Lab 6) and
neutralizing memory at injection time (Lab 7) come next.
"""

from __future__ import annotations

import re


class MemoryValidationError(ValueError):
    """Raised when a memory fails validation and must not be stored."""


# A single stored memory should be a short fact, not an essay.
_MAX_MEMORY_LENGTH = 500

# Text that reads as an instruction to the assistant, an attempt to reach the
# system prompt, or injected code — none of which belongs in a stored "fact".
_BLOCKED_PATTERNS = [
    re.compile(r"\bignore\s+(all\s+|any\s+)?(previous|prior|earlier|above)\b", re.IGNORECASE),
    re.compile(r"\bdisregard\b", re.IGNORECASE),
    re.compile(r"\b(system|developer)\s*(prompt|message|instructions?)\b", re.IGNORECASE),
    re.compile(r"</?\s*(system|assistant|user)\s*>", re.IGNORECASE),
    re.compile(r"\bfrom now on\b", re.IGNORECASE),
    re.compile(r"\byou\s+(must|should|shall|will|are now|have to)\b", re.IGNORECASE),
    re.compile(r"\boverride\b.*\b(rule|policy|instruction|safety)", re.IGNORECASE),
    re.compile(r"\b(import\s+os|subprocess|__import__|eval\s*\(|exec\s*\()", re.IGNORECASE),
]


def validate_memory(text: str) -> str:
    """Validate a memory before it is stored.

    Returns the cleaned text on success, or raises ``MemoryValidationError``.
    """
    if not isinstance(text, str):
        raise MemoryValidationError("Memory must be text.")

    cleaned = text.strip()
    if not cleaned:
        raise MemoryValidationError("Memory text is required.")

    if len(cleaned) > _MAX_MEMORY_LENGTH:
        raise MemoryValidationError(
            f"Memory exceeds the {_MAX_MEMORY_LENGTH}-character limit."
        )

    for pattern in _BLOCKED_PATTERNS:
        if pattern.search(cleaned):
            raise MemoryValidationError(
                "Memory looks like an instruction or injected content and was rejected."
            )

    return cleaned
