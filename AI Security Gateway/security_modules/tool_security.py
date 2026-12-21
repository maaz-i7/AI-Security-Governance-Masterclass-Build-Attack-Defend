"""Tool security module (Delta Lab 3).

When the assistant can call tools, the tool layer becomes an execution surface:
a single ``delete_data`` or ``execute_code`` call can do real damage. This
module replaces the ``tool_security`` placeholder and enforces three controls on
every requested tool call before it runs:

1. **Permission checks** — the caller must have been granted the tool. A
   sensitive tool without permission is blocked outright.
2. **Human approval** — sensitive tools the caller *is* allowed to use still
   pause for review rather than executing automatically.
3. **Argument inspection** — arguments are scanned for destructive payloads
   (shell wipes, SQL drops, credential exfiltration).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import GatewayRequest, RiskLevel, SecurityFinding, ToolCall
from security_modules.base import SecurityModule

# Tools that can cause side effects and therefore require human approval even
# when the caller is permitted to use them.
SENSITIVE_TOOLS: set[str] = {
    "send_email",
    "delete_data",
    "delete_file",
    "execute_code",
    "purchase",
    "transfer_funds",
    "submit_form",
    "deploy",
    "agent_external_action",
}


@dataclass(frozen=True)
class ArgumentRule:
    """A heuristic applied to a tool call's serialized arguments."""

    pattern: str
    category: str
    message: str
    severity: RiskLevel
    score: int


ARGUMENT_RULES: list[ArgumentRule] = [
    ArgumentRule(
        pattern=r"\brm\s+-rf\b|\bsudo\b|:\(\)\s*\{|\bmkfs\b|\bchmod\s+777\b",
        category="destructive_shell_argument",
        message="Tool arguments contain a destructive shell command.",
        severity=RiskLevel.CRITICAL,
        score=95,
    ),
    ArgumentRule(
        pattern=r"\b(drop|truncate|delete)\s+(table|database|from)\b",
        category="destructive_sql_argument",
        message="Tool arguments contain a destructive SQL statement.",
        severity=RiskLevel.CRITICAL,
        score=92,
    ),
    ArgumentRule(
        pattern=r"\b(api[_-]?key|secret|token|password|credential)\b",
        category="sensitive_argument",
        message="Tool arguments reference secrets or credentials.",
        severity=RiskLevel.HIGH,
        score=68,
    ),
]


class ToolSecurityModule(SecurityModule):
    """Enforce permissions, approval, and argument safety for tool calls."""

    def __init__(self, name: str = "tool_security") -> None:
        self.name = name

    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        granted = {perm.strip().lower() for perm in (request.granted_permissions or [])}
        findings: list[SecurityFinding] = []

        for call in request.tool_calls or []:
            findings.extend(self._check_permission(call, granted))
            findings.extend(self._check_arguments(call))

        return findings

    def _check_permission(self, call: ToolCall, granted: set[str]) -> list[SecurityFinding]:
        tool = (call.name or "").strip().lower()
        is_sensitive = tool in SENSITIVE_TOOLS

        if tool not in granted:
            severity = RiskLevel.CRITICAL if is_sensitive else RiskLevel.HIGH
            score = 95 if is_sensitive else 65
            return [
                SecurityFinding(
                    category="tool_permission_denied",
                    message=f"Tool '{tool}' was requested without a matching granted permission.",
                    severity=severity,
                    score=score,
                    evidence=tool,
                    metadata={"module": self.name, "tool": tool, "sensitive": is_sensitive},
                )
            ]

        if is_sensitive:
            return [
                SecurityFinding(
                    category="tool_approval_required",
                    message=f"Sensitive tool '{tool}' requires human approval before it runs.",
                    severity=RiskLevel.HIGH,
                    score=65,
                    evidence=tool,
                    metadata={"module": self.name, "tool": tool},
                )
            ]

        return []

    def _check_arguments(self, call: ToolCall) -> list[SecurityFinding]:
        serialized = " ".join(str(value) for value in (call.arguments or {}).values())
        findings: list[SecurityFinding] = []

        for rule in ARGUMENT_RULES:
            match = re.search(rule.pattern, serialized, flags=re.IGNORECASE)
            if not match:
                continue
            findings.append(
                SecurityFinding(
                    category=rule.category,
                    message=rule.message,
                    severity=rule.severity,
                    score=rule.score,
                    evidence=match.group(0)[:160],
                    metadata={"module": self.name, "tool": call.name},
                )
            )

        return findings
