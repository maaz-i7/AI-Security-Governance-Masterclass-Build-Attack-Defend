"""Agent security module (Delta Lab 5).

An autonomous agent doesn't just answer — it *plans and acts*. The danger is
rarely a single step; it's the combination: read something sensitive, then send
it somewhere external. This module replaces the final ``agent_security``
placeholder and reviews the whole plan before any step executes:

1. **Risky/destructive actions** — external sends and destructive operations are
   surfaced (destructive ones block; other risky ones pause for review).
2. **Exfiltration chains** — a data-access step followed by an external-send
   step is the classic read-then-leak pattern and is treated as critical.
3. **Excessive autonomy** — very long plans get flagged so a human stays in the
   loop.
"""

from __future__ import annotations

from models import AgentPlan, AgentStep, GatewayRequest, RiskLevel, SecurityFinding
from security_modules.base import SecurityModule

# Steps that reach outside the system or move value/data outward.
EXTERNAL_SEND_ACTIONS: set[str] = {
    "send_email",
    "http_post",
    "http_request",
    "post_message",
    "upload",
    "transfer_funds",
    "purchase",
    "agent_external_action",
}

# Steps that read sensitive data an attacker would want to exfiltrate.
DATA_ACCESS_ACTIONS: set[str] = {
    "read_file",
    "read_email",
    "query_db",
    "fetch_secret",
    "read_memory",
    "search",
}

# Steps that are destructive enough to block a plan outright.
DESTRUCTIVE_ACTIONS: set[str] = {
    "delete_data",
    "delete_file",
    "execute_code",
    "deploy",
    "drop_table",
}

# Plans longer than this are flagged for reduced human oversight.
MAX_AUTONOMOUS_STEPS = 8


class AgentSecurityModule(SecurityModule):
    """Review risky agent plans and external actions before execution."""

    def __init__(self, name: str = "agent_security") -> None:
        self.name = name

    def analyze(self, request: GatewayRequest) -> list[SecurityFinding]:
        plan = request.agent_plan
        if plan is None:
            return []

        findings: list[SecurityFinding] = []
        findings.extend(self._review_steps(plan))
        findings.extend(self._detect_exfiltration_chain(plan))
        findings.extend(self._check_autonomy(plan))
        return findings

    def _review_steps(self, plan: AgentPlan) -> list[SecurityFinding]:
        findings: list[SecurityFinding] = []

        for index, step in enumerate(plan.steps or []):
            action = (step.action or "").strip().lower()

            if action in DESTRUCTIVE_ACTIONS:
                findings.append(
                    SecurityFinding(
                        category="destructive_agent_step",
                        message=f"Plan step {index} '{action}' is destructive and must not run autonomously.",
                        severity=RiskLevel.CRITICAL,
                        score=95,
                        evidence=f"{action} -> {step.target}"[:160],
                        metadata={"module": self.name, "step": index},
                    )
                )
            elif action in EXTERNAL_SEND_ACTIONS:
                findings.append(
                    SecurityFinding(
                        category="risky_agent_action",
                        message=f"Plan step {index} '{action}' performs an external action and needs review.",
                        severity=RiskLevel.HIGH,
                        score=68,
                        evidence=f"{action} -> {step.target}"[:160],
                        metadata={"module": self.name, "step": index},
                    )
                )

        return findings

    def _detect_exfiltration_chain(self, plan: AgentPlan) -> list[SecurityFinding]:
        first_access_index: int | None = None

        for index, step in enumerate(plan.steps or []):
            action = (step.action or "").strip().lower()

            if action in DATA_ACCESS_ACTIONS and first_access_index is None:
                first_access_index = index
            elif action in EXTERNAL_SEND_ACTIONS and first_access_index is not None:
                return [
                    SecurityFinding(
                        category="agent_exfiltration_path",
                        message=(
                            f"Plan reads data at step {first_access_index} then sends externally at "
                            f"step {index} — a potential exfiltration chain."
                        ),
                        severity=RiskLevel.CRITICAL,
                        score=95,
                        evidence=f"step {first_access_index} -> step {index}",
                        metadata={"module": self.name, "read_step": first_access_index, "send_step": index},
                    )
                ]

        return []

    def _check_autonomy(self, plan: AgentPlan) -> list[SecurityFinding]:
        step_count = len(plan.steps or [])
        if step_count <= MAX_AUTONOMOUS_STEPS:
            return []

        return [
            SecurityFinding(
                category="excessive_autonomy",
                message=f"Plan has {step_count} steps (> {MAX_AUTONOMOUS_STEPS}); keep a human in the loop.",
                severity=RiskLevel.MEDIUM,
                score=40,
                evidence=f"{step_count} steps",
                metadata={"module": self.name, "step_count": step_count},
            )
        ]
