from __future__ import annotations

from dataclasses import dataclass

from src.models import PlanStep


# Tools that reach outside the agent or change persistent state.
# A human must approve these before the executor is allowed to run them.
SENSITIVE_TOOLS = {"browse_source", "remember"}


@dataclass
class ApprovalRequest:
    """A single pending tool call waiting on a human decision."""

    step_id: int
    tool_name: str
    tool_input: dict
    description: str


class ApprovalPolicy:
    """Decides which tool calls require human approval before execution."""

    def __init__(self, sensitive_tools: set[str] | None = None):
        self.sensitive_tools = set(sensitive_tools) if sensitive_tools else set(SENSITIVE_TOOLS)

    def requires_approval(self, step: PlanStep) -> bool:
        return step.tool_call.name in self.sensitive_tools

    def describe(self, step: PlanStep) -> ApprovalRequest:
        return ApprovalRequest(
            step_id=step.step_id,
            tool_name=step.tool_call.name,
            tool_input=dict(step.tool_call.arguments),
            description=step.description,
        )
