"""Placeholder modules for the Section 13 base lab.

These modules are intentionally lightweight. They show where later delta labs
will plug into the gateway without implementing those full controls yet.
"""

from __future__ import annotations

from models import GatewayRequest, SecurityFinding
from security_modules.base import SecurityModule


class PlaceholderSecurityModule(SecurityModule):
    """No-op module used to reserve a slot in the gateway pipeline."""

    def __init__(self, name: str, future_lab: str) -> None:
        self.name = name
        self.future_lab = future_lab

    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        # The base lab only proves the gateway pipeline.
        # Later delta labs replace these placeholders with real checks.
        return []


def default_placeholder_modules() -> list[SecurityModule]:
    """Return the module slots students will implement in later labs."""

    return [
        PlaceholderSecurityModule("prompt_validation", "Integrate Prompt Validation"),
        PlaceholderSecurityModule("rag_security", "Integrate RAG Security"),
        PlaceholderSecurityModule("tool_security", "Integrate Tool Security"),
        PlaceholderSecurityModule("memory_security", "Integrate Memory Security"),
        PlaceholderSecurityModule("agent_security", "Integrate Agent Security"),
    ]
