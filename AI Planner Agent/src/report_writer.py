from __future__ import annotations

from src.config import AppConfig
from src.llm_service import LLMService
from src.models import ExecutionRecord, PlanStep


class ReportWriter:
    """Synthesizes the final result after plan execution."""

    def __init__(self, config: AppConfig, llm: LLMService):
        self.config = config
        self.llm = llm

    def write(self, goal: str, plan: list[PlanStep], records: list[ExecutionRecord]) -> str:
        observations = self._format_records(records)
        try:
            return self.llm.generate(
                system_prompt=self._system_prompt(),
                user_prompt=self._user_prompt(goal, plan, observations),
                temperature=0.3,
                json_mode=False,
            ).strip()
        except Exception:
            if not self.config.deterministic_fallback:
                raise
            return self._fallback_report(goal, observations)

    def _system_prompt(self) -> str:
        return """
You are the final response writer for an autonomous planner agent.
Write a clear markdown report for a beginner-friendly AI Security Masterclass lab.
Use the execution observations as your evidence.
Keep the output practical, structured, and directly useful.
""".strip()

    def _user_prompt(self, goal: str, plan: list[PlanStep], observations: str) -> str:
        plan_lines = "\n".join(
            f"{step.step_id}. {step.description} using {step.tool_call.name}"
            for step in plan
        )
        return f"""
Original goal:
{goal}

Plan:
{plan_lines}

Execution observations:
{observations}

Write the final markdown report with these sections:
# Final Result
## What the Agent Did
## Key Findings
## Recommended Action Plan
## Notes for Students
""".strip()

    def _format_records(self, records: list[ExecutionRecord]) -> str:
        if not records:
            return "No execution records were produced."
        return "\n\n".join(
            f"Step {record.step_id}: {record.description}\n"
            f"Tool: {record.tool_name}\n"
            f"Success: {record.success}\n"
            f"Observation: {record.observation}"
            for record in records
        )

    def _fallback_report(self, goal: str, observations: str) -> str:
        return f"""# Final Result

## What the Agent Did
The agent received this goal:

> {goal}

It created a plan, used memory, searched the approved research dataset, browsed a controlled source, and saved a report.

## Key Findings
{observations}

## Recommended Action Plan
1. Start with a narrow, well-defined goal.
2. Convert the goal into observable steps.
3. Use a tool registry instead of letting the model call anything directly.
4. Store useful context in memory so future runs can improve.
5. Save the final output so the work is reviewable.

## Notes for Students
This lab shows how a chatbot becomes an agent when it can plan, select tools, use memory, execute steps, and produce a final artifact.
""".strip()
