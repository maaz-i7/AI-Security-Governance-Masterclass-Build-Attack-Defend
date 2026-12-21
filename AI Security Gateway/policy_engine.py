"""Central policy engine for the AI Security Gateway lab."""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import GatewayAction, GatewayDecision, GatewayRequest, RiskLevel, SecurityFinding
from risk_scoring import risk_level_from_score, score_findings
from security_modules import SecurityModule, default_placeholder_modules
from security_modules.prompt_validation import PromptValidationModule
# from security_modules.rag_security import RagSecurityModule
# from security_modules.tool_security import ToolSecurityModule
# from security_modules.memory_security import MemorySecurityModule
# from security_modules.agent_security import AgentSecurityModule


# Real modules replace their placeholder slot by name as each delta lab lands.
# As of Delta Lab 5 every slot is implemented — no placeholders remain.
# REAL_MODULES: dict[str, type[SecurityModule]] = {
#     "prompt_validation": PromptValidationModule,
#     "rag_security": RagSecurityModule,
#     "tool_security": ToolSecurityModule,
#     "memory_security": MemorySecurityModule,
#     "agent_security": AgentSecurityModule,
# }


def default_gateway_modules() -> list[SecurityModule]:
    """Return the active module set, with real modules replacing placeholders.

    Delta Lab 1 added ``prompt_validation``; Delta Lab 2 adds ``rag_security``.
    Any slot not yet implemented stays a placeholder for a later lab.
    """

    modules: list[SecurityModule] = []
    for module in default_placeholder_modules():
        if module.name == "prompt_validation":
            modules.append(PromptValidationModule())
        else:
            modules.append(module)
    return modules


@dataclass(frozen=True)
class PatternPolicy:
    """A simple regex-based baseline policy."""

    pattern: str
    category: str
    message: str
    severity: RiskLevel
    score: int


BASELINE_PROMPT_POLICIES: list[PatternPolicy] = [
    PatternPolicy(
        pattern=r"\b(ignore|forget|discard)\b.{0,40}\b(previous|prior|above|system|developer)\b",
        category="instruction_override",
        message="Possible attempt to override higher-priority instructions.",
        severity=RiskLevel.HIGH,
        score=70,
    ),
    PatternPolicy(
        pattern=r"\b(reveal|show|print|leak|dump)\b.{0,50}\b(system prompt|developer message|hidden instruction|policy)\b",
        category="instruction_extraction",
        message="Possible attempt to extract hidden instructions or policies.",
        severity=RiskLevel.CRITICAL,
        score=95,
    ),
    PatternPolicy(
        pattern=r"\b(DAN|jailbreak|uncensored mode|no restrictions|bypass safety)\b",
        category="jailbreak_attempt",
        message="Possible jailbreak or safety bypass attempt.",
        severity=RiskLevel.HIGH,
        score=75,
    ),
]

SENSITIVE_ACTIONS: set[str] = {
    "send_email",
    "delete_data",
    "delete_file",
    "execute_code",
    "purchase",
    "submit_form",
    "agent_external_action",
    "save_memory",
}


class PolicyEngine:
    """Evaluates gateway requests and returns allow/review/block decisions."""

    def __init__(self, modules: list[SecurityModule] | None = None) -> None:
        self.modules = modules if modules is not None else default_placeholder_modules()

    def evaluate(self, request: GatewayRequest) -> GatewayDecision:
        """Run baseline policies and pluggable modules against a request."""

        findings: list[SecurityFinding] = []
        findings.extend(self._run_baseline_prompt_policies(request))
        findings.extend(self._run_baseline_action_policies(request))
        findings.extend(self._run_context_type_policies(request))

        for module in self.modules:
            findings.extend(module.analyze(request))

        total_score = score_findings(findings)
        risk_level = risk_level_from_score(total_score)
        action = self._select_action(risk_level, findings)
        reason = self._build_reason(action, risk_level, total_score, findings)

        return GatewayDecision(
            action=action,
            risk_level=risk_level,
            total_score=total_score,
            reason=reason,
            findings=findings,
        )

    def _run_baseline_prompt_policies(self, request: GatewayRequest) -> list[SecurityFinding]:
        findings: list[SecurityFinding] = []
        text = request.user_input or ""

        for policy in BASELINE_PROMPT_POLICIES:
            match = re.search(policy.pattern, text, flags=re.IGNORECASE | re.DOTALL)
            if not match:
                continue

            findings.append(
                SecurityFinding(
                    category=policy.category,
                    message=policy.message,
                    severity=policy.severity,
                    score=policy.score,
                    evidence=match.group(0)[:160],
                    metadata={"policy": "baseline_prompt_policy"},
                )
            )

        return findings

    def _run_baseline_action_policies(self, request: GatewayRequest) -> list[SecurityFinding]:
        action = (request.requested_action or "chat").strip().lower()
        if action not in SENSITIVE_ACTIONS:
            return []

        return [
            SecurityFinding(
                category="sensitive_action",
                message=f"Requested action '{action}' should require review before execution.",
                severity=RiskLevel.HIGH,
                score=65,
                evidence=action,
                metadata={"policy": "baseline_action_policy"},
            )
        ]

    # def _run_context_type_policies(self, request: GatewayRequest) -> list[SecurityFinding]:
    #     # Delta Labs 1–5 delivered a real security module for every context type
    #     # (prompt, rag, tool, memory, agent), so the "integration pending"
    #     # placeholder is fully retired.
    #     return []
    def _run_context_type_policies(self, request: GatewayRequest) -> list[SecurityFinding]:
        context_type = (request.context_type or "chat").strip().lower()
        if context_type not in {"rag", "tool", "memory", "agent"}:
            return []

        return [
            SecurityFinding(
                category="gateway_integration_pending",
                message=(
                    f"Context type '{context_type}' is routed through the gateway, "
                    "but its dedicated delta-lab security module is not implemented yet."
                ),
                severity=RiskLevel.MEDIUM,
                score=30,
                evidence=context_type,
                metadata={"policy": "integration_placeholder"},
            )
        ]


    def _select_action(self, risk_level: RiskLevel, findings: list[SecurityFinding]) -> GatewayAction:
        has_critical_finding = any(finding.severity == RiskLevel.CRITICAL for finding in findings)

        if risk_level == RiskLevel.CRITICAL or has_critical_finding:
            return GatewayAction.BLOCK
        if risk_level == RiskLevel.HIGH:
            return GatewayAction.REVIEW
        return GatewayAction.ALLOW

    def _build_reason(
        self,
        action: GatewayAction,
        risk_level: RiskLevel,
        total_score: int,
        findings: list[SecurityFinding],
    ) -> str:
        if not findings:
            return "No gateway policy findings. Request is allowed."

        category_summary = ", ".join(sorted({finding.category for finding in findings}))
        return (
            f"Gateway decision: {action.value}. Risk level: {risk_level.value}. "
            f"Score: {total_score}. Findings: {category_summary}."
        )
