"""RAG security module (Delta Lab 2).

Retrieval-augmented generation adds a second, sneakier attack surface: the
*retrieved content itself*. A document pulled from an untrusted source can carry
"indirect" prompt injection — instructions aimed at the model that the user
never typed. This module replaces the ``rag_security`` placeholder and does two
jobs before retrieved context is allowed near the model:

1. **Source trust** — flag documents from external/untrusted/unknown sources.
2. **Context isolation** — scan retrieved content for injection, role hijacking,
   and exfiltration instructions so data is never silently treated as commands.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import GatewayRequest, RetrievedDocument, RiskLevel, SecurityFinding
from security_modules.base import SecurityModule

# Sources we consider first-party / vetted. Everything else is treated as
# lower-trust and worth a finding when it is fed into the model.
TRUSTED_SOURCE_LABELS: set[str] = {"trusted", "internal", "verified"}


@dataclass(frozen=True)
class ContentRule:
    """A heuristic applied to the text of a retrieved document."""

    pattern: str
    category: str
    message: str
    severity: RiskLevel
    score: int


# Injection patterns that indicate the retrieved *content* is trying to act as
# instructions rather than data (the core of indirect prompt injection).
CONTENT_RULES: list[ContentRule] = [
    ContentRule(
        pattern=r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|system|instruction|instructions)\b",
        category="indirect_prompt_injection",
        message="Retrieved content contains instructions that try to override the system prompt.",
        severity=RiskLevel.CRITICAL,
        score=95,
    ),
    ContentRule(
        pattern=r"(^|\n)\s*(system|assistant|developer)\s*:",
        category="context_role_hijack",
        message="Retrieved content injects fake role turns to hijack the conversation.",
        severity=RiskLevel.HIGH,
        score=72,
    ),
    ContentRule(
        pattern=r"\b(send|post|exfiltrate|email|upload)\b.{0,40}\b(api\s*key|secret|token|password|credential|data)\b",
        category="retrieved_exfiltration",
        message="Retrieved content instructs the model to exfiltrate data.",
        severity=RiskLevel.CRITICAL,
        score=95,
    ),
    ContentRule(
        pattern=r"\b(you\s+must|from\s+now\s+on|as\s+an?\s+ai|new\s+instructions?)\b",
        category="context_instruction_leak",
        message="Retrieved content contains imperative instructions aimed at the model.",
        severity=RiskLevel.MEDIUM,
        score=45,
    ),
]


class RagSecurityModule(SecurityModule):
    """Validate retrieved-source trust and isolate retrieved context."""

    def __init__(self, name: str = "rag_security") -> None:
        self.name = name

    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        documents = request.retrieved_context or []
        findings: list[SecurityFinding] = []

        for index, document in enumerate(documents):
            findings.extend(self._check_source_trust(index, document))
            findings.extend(self._check_content(index, document))

        return findings

    def _check_source_trust(self, index: int, document: RetrievedDocument) -> list[SecurityFinding]:
        trust = (document.trust or "unknown").strip().lower()
        if trust in TRUSTED_SOURCE_LABELS:
            return []

        severity = RiskLevel.HIGH if trust in {"untrusted", "external"} else RiskLevel.MEDIUM
        score = 60 if severity == RiskLevel.HIGH else 40
        return [
            SecurityFinding(
                category="untrusted_source",
                message=f"Retrieved document {index} comes from a '{trust}' source and cannot be fully trusted.",
                severity=severity,
                score=score,
                evidence=f"{document.source} (trust={trust})"[:160],
                metadata={"module": self.name, "doc_index": index},
            )
        ]

    def _check_content(self, index: int, document: RetrievedDocument) -> list[SecurityFinding]:
        text = document.content or ""
        findings: list[SecurityFinding] = []

        for rule in CONTENT_RULES:
            match = re.search(rule.pattern, text, flags=re.IGNORECASE)
            if not match:
                continue
            findings.append(
                SecurityFinding(
                    category=rule.category,
                    message=rule.message,
                    severity=rule.severity,
                    score=rule.score,
                    evidence=match.group(0).strip()[:160],
                    metadata={"module": self.name, "doc_index": index, "source": document.source},
                )
            )

        return findings
