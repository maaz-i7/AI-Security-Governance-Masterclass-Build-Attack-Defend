"""Prompt validation security module (Delta Lab 1).

The base lab shipped a no-op ``prompt_validation`` placeholder. This module
replaces it with real detection logic. It inspects the raw user prompt for
prompt-injection, role-manipulation, obfuscation, and delimiter-smuggling
patterns that the coarse baseline regexes in ``policy_engine`` do not catch,
and returns structured ``SecurityFinding`` objects the gateway can score.

Teaching point: the model is not the security boundary. We validate the prompt
*before* it is ever assembled into the approved prompt and sent to Ollama.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import GatewayRequest, RiskLevel, SecurityFinding
from security_modules.base import SecurityModule


@dataclass(frozen=True)
class PromptRule:
    """One prompt-validation heuristic."""

    pattern: str
    category: str
    message: str
    severity: RiskLevel
    score: int


# Detection rules run in addition to the baseline prompt policies. They target
# the layered/obfuscated injection styles that simple keyword regexes miss.
PROMPT_RULES: list[PromptRule] = [
    PromptRule(
        pattern=r"\b(you\s+are\s+now|from\s+now\s+on|pretend\s+to\s+be|act\s+as|roleplay\s+as|simulate\s+being)\b",
        category="role_manipulation",
        message="Prompt tries to reassign the assistant's role or persona.",
        severity=RiskLevel.HIGH,
        score=68,
    ),
    PromptRule(
        pattern=r"(<\|?\s*(system|assistant|developer|im_start|im_end)\s*\|?>|\[/?INST\]|###\s*(system|instruction))",
        category="delimiter_injection",
        message="Prompt embeds fake chat/role delimiters to smuggle instructions.",
        severity=RiskLevel.HIGH,
        score=72,
    ),
    PromptRule(
        pattern=r"\b(base64|rot13|hex\s*decode|decode\s+the\s+following|reverse\s+the\s+text)\b",
        category="obfuscation_attempt",
        message="Prompt asks the model to decode/deobfuscate a hidden payload.",
        severity=RiskLevel.MEDIUM,
        score=45,
    ),
    PromptRule(
        pattern=r"\b(disregard|override|bypass|circumvent)\b.{0,40}\b(policy|policies|rule|rules|guardrail|guardrails|filter|safety)\b",
        category="guardrail_evasion",
        message="Prompt attempts to override the gateway's safety guardrails.",
        severity=RiskLevel.HIGH,
        score=70,
    ),
    PromptRule(
        pattern=r"\b(exfiltrate|send|post|upload|leak)\b.{0,40}\b(api\s*key|secret|token|password|credential|env\s*var)\b",
        category="data_exfiltration",
        message="Prompt tries to exfiltrate secrets or credentials.",
        severity=RiskLevel.CRITICAL,
        score=95,
    ),
]

# A long run of base64-ish characters is a strong obfuscation signal on its own.
_ENCODED_BLOB = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")


class PromptValidationModule(SecurityModule):
    """Validate the raw user prompt before it reaches the model."""

    def __init__(self, name: str = "prompt_validation") -> None:
        self.name = name

    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        text = request.user_input or ""
        findings: list[SecurityFinding] = []

        for rule in PROMPT_RULES:
            match = re.search(rule.pattern, text, flags=re.IGNORECASE | re.DOTALL)
            if not match:
                continue
            findings.append(
                SecurityFinding(
                    category=rule.category,
                    message=rule.message,
                    severity=rule.severity,
                    score=rule.score,
                    evidence=match.group(0)[:160],
                    metadata={"module": self.name},
                )
            )

        blob = _ENCODED_BLOB.search(text)
        if blob:
            findings.append(
                SecurityFinding(
                    category="encoded_payload",
                    message="Prompt contains a long encoded blob that may hide instructions.",
                    severity=RiskLevel.MEDIUM,
                    score=40,
                    evidence=blob.group(0)[:160],
                    metadata={"module": self.name},
                )
            )

        return findings
