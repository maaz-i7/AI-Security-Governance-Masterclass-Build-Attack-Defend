from __future__ import annotations

from src.config import AppConfig
from src.llm_service import LLMService
from src.memory_store import MemoryStore
from src.models import AgentRunResult, ExecutionRecord, PlanStep, now_iso
from src.planner_agent import PlannerAgent
from src.report_writer import ReportWriter
from src.tools import ToolRegistry


class AutonomousPlannerAgent:
    """Coordinates planning, tool execution, memory, and final output."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.memory = MemoryStore(config.memory_path)
        self.llm = LLMService(config)
        self.tools = ToolRegistry(config, self.memory)
        self.planner = PlannerAgent(config, self.llm, self.tools)
        self.report_writer = ReportWriter(config, self.llm)

    def run(self, goal: str) -> AgentRunResult:
        memory_context = self.memory.format_for_prompt(goal)
        plan = self.planner.create_plan(goal, memory_context)
        records = self._execute_plan(plan)
        final_answer = self.report_writer.write(goal, plan, records)
        report_path = self._save_final_report(goal, final_answer)
        return AgentRunResult(
            goal=goal,
            plan=plan,
            records=records,
            final_answer=final_answer,
            report_path=report_path,
        )

    def _execute_plan(self, plan: list[PlanStep]) -> list[ExecutionRecord]:
        records: list[ExecutionRecord] = []
        for step in plan[: self.config.max_steps]:
            started_at = now_iso()
            tool_input = dict(step.tool_call.arguments)
            if step.tool_call.name == "save_report":
                tool_input = self._hydrate_save_report_input(tool_input, records)
            result = self.tools.execute(step.tool_call.name, tool_input)
            records.append(
                ExecutionRecord(
                    step_id=step.step_id,
                    description=step.description,
                    tool_name=step.tool_call.name,
                    tool_input=tool_input,
                    observation=result.content,
                    success=result.success,
                    started_at=started_at,
                    finished_at=now_iso(),
                )
            )
        return records

    def _hydrate_save_report_input(
        self,
        tool_input: dict[str, str],
        records: list[ExecutionRecord],
    ) -> dict[str, str]:
        content = tool_input.get("content", "").strip()
        if content and "will be generated" not in content.lower():
            return tool_input

        evidence = "\n\n".join(
            f"## Step {record.step_id}: {record.description}\n\n{record.observation}"
            for record in records
        )
        return {
            "title": tool_input.get("title", "Autonomous Planner Agent Report"),
            "content": evidence or "No observations were collected before saving.",
        }

    def _save_final_report(self, goal: str, final_answer: str) -> str | None:
        result = self.tools.execute(
            "save_report",
            {
                "title": "Final Autonomous Planner Agent Output",
                "content": final_answer,
            },
        )
        if not result.success:
            return None
        marker = "Saved report to "
        if marker in result.content:
            return result.content.split(marker, 1)[1].strip()
        return result.content