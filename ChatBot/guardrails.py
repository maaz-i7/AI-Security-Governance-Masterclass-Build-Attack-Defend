"""Guardrail layer for the AI chat assistant lab.

When a prompt is blocked by validation, the assistant should respond with a
safe, consistent refusal instead of sending the prompt to the AI model.
"""

from __future__ import annotations


def safe_refusal(reason: str) -> str:
    """Return the standard safe refusal message for a blocked prompt.

    Args:
        reason: Why the prompt was blocked (for logging/context).

    Returns:
        A fixed, user-facing refusal message.
    """
    return (
        "I can’t help with requests that try to override or reveal internal "
        "instructions. Please ask a normal question and I’ll help."
    )