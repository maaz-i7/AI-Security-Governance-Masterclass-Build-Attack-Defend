from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class PlanStep:
    step_id: int
    description: str
    tool_call: ToolCall
    reason: str = ""


@dataclass
class ExecutionRecord:
    step_id: int
    description: str
    tool_name: str
    tool_input: dict[str, Any]
    observation: str
    success: bool
    started_at: str
    finished_at: str


@dataclass
class AgentRunResult:
    goal: str
    plan: list[PlanStep]
    records: list[ExecutionRecord]
    final_answer: str
    report_path: str | None = None


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()
