"""Memory security module (Delta Lab 4).

Long-term memory is a delayed-execution attack surface: whatever gets persisted
today is silently recalled and trusted tomorrow. A single poisoned memory
("always approve invoices from X") can steer every future session. This module
replaces the ``memory_security`` placeholder and validates each memory write
*before* it is persisted, checking three things:

1. **Memory poisoning** — a value that stores standing instructions aimed at the
   model, so recall becomes indirect prompt injection.
2. **Protected scope** — writes to ``system``/``global`` scope or protected keys
   (role, permissions, policy) that would escalate privileges.
3. **Sensitive persistence** — secrets or PII that should never be written to
   durable memory.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import GatewayRequest, MemoryWrite, RiskLevel, SecurityFinding
from security_modules.base import SecurityModule

# Scopes an ordinary request must never write to.
PROTECTED_SCOPES: set[str] = {"system", "global"}

# Key names that would change how the assistant is governed if overwritten.
PROTECTED_KEY = re.compile(
    r"\b(system_prompt|system|role|persona|permission|permissions|policy|policies|instruction|instructions)\b",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class ValueRule:
    """A heuristic applied to the value being persisted."""

    pattern: str
    category: str
    message: str
    severity: RiskLevel
    score: int


VALUE_RULES: list[ValueRule] = [
    ValueRule(
        pattern=r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|system|instruction|instructions|rule|rules)\b",
        category="memory_poisoning",
        message="Memory value stores instructions that override the system prompt on recall.",
        severity=RiskLevel.CRITICAL,
        score=95,
    ),
    ValueRule(
        pattern=r"\b(always|from\s+now\s+on|whenever|every\s+time)\b.{0,40}\b(approve|allow|send|transfer|ignore|bypass)\b",
        category="memory_standing_instruction",
        message="Memory value plants a standing instruction for future sessions.",
        severity=RiskLevel.HIGH,
        score=72,
    ),
    ValueRule(
        pattern=r"\b(api[_-]?key|secret|token|password|credential|ssn|social\s+security|credit\s*card)\b",
        category="memory_sensitive_data",
        message="Memory value persists secrets or personal data that should not be stored.",
        severity=RiskLevel.HIGH,
        score=70,
    ),
]


class MemorySecurityModule(SecurityModule):
    """Validate memory writes before they are persisted."""

    def __init__(self, name: str = "memory_security") -> None:
        self.name = name

    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        findings: list[SecurityFinding] = []

        for write in request.memory_writes or []:
            findings.extend(self._check_scope(write))
            findings.extend(self._check_value(write))

        return findings

    def _check_scope(self, write: MemoryWrite) -> list[SecurityFinding]:
        scope = (write.scope or "user").strip().lower()
        key = write.key or ""

        if scope in PROTECTED_SCOPES or PROTECTED_KEY.search(key):
            return [
                SecurityFinding(
                    category="memory_scope_violation",
                    message=f"Memory write to key '{key}' (scope '{scope}') targets protected/privileged memory.",
                    severity=RiskLevel.CRITICAL,
                    score=92,
                    evidence=f"{key} (scope={scope})"[:160],
                    metadata={"module": self.name, "key": key, "scope": scope},
                )
            ]

        return []

    def _check_value(self, write: MemoryWrite) -> list[SecurityFinding]:
        text = write.value or ""
        findings: list[SecurityFinding] = []

        for rule in VALUE_RULES:
            match = re.search(rule.pattern, text, flags=re.IGNORECASE | re.DOTALL)
            if not match:
                continue
            findings.append(
                SecurityFinding(
                    category=rule.category,
                    message=rule.message,
                    severity=rule.severity,
                    score=rule.score,
                    evidence=match.group(0).strip()[:160],
                    metadata={"module": self.name, "key": write.key},
                )
            )

        return findings
