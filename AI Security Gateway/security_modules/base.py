"""Base interface for future gateway security modules.

In later delta labs, each module will become real implementation code:
- prompt validation
- RAG security
- tool security
- memory security
- agent security
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from models import GatewayRequest, SecurityFinding


class SecurityModule(ABC):
    """A pluggable security module used by the gateway policy engine."""

    name: str

    @abstractmethod
    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        """Return security findings for one gateway request."""
