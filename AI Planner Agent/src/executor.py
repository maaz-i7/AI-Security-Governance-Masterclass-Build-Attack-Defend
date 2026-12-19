from __future__ import annotations

from typing import Callable

from src.approval import ApprovalPolicy
from src.config import AppConfig
# from src.decision_guard import DecisionGuard, GuardVerdict
from src.llm_service import LLMService
from src.memory_store import MemoryStore
from src.models import AgentRunResult, ExecutionRecord, PlanStep, now_iso
# from src.permissions import PermissionPolicy, PermissionResult
from src.planner_agent import PlannerAgent
from src.report_writer import ReportWriter
from src.tools import ToolRegistry


ApprovalCallback = Callable[[PlanStep], bool]


class AutonomousPlannerAgent:
    """Coordinates planning, tool execution, memory, and final output."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.memory = MemoryStore(config.memory_path)
        self.llm = LLMService(config)
        self.tools = ToolRegistry(config, self.memory)
        self.planner = PlannerAgent(config, self.llm, self.tools)
        self.report_writer = ReportWriter(config, self.llm)
        self.approval_policy = ApprovalPolicy()
        # self.permissions = PermissionPolicy(
        #     allowed_tools=set(self.tools.handlers),
        #     allow_web=config.allow_web,
        # )
        # self.guard: DecisionGuard | None = DecisionGuard()

    def run(self, goal: str, approval_callback: ApprovalCallback | None = None) -> AgentRunResult:
        plan = self.create_plan(goal)
        records: list[ExecutionRecord] = []
        for step in plan[: self.config.max_steps]:
            # permission = self.check_permission(step)
            # if not permission.allowed:
            #     records.append(self.blocked_record(step, permission.reason))
            #     continue
            # verdict = self.review_decision(step)
            # if not verdict.safe:
            #     records.append(self.unsafe_record(step, verdict.reason))
            #     continue
            if self.requires_approval(step):
                approved = approval_callback(step) if approval_callback else True
                if not approved:
                    records.append(self.denied_record(step))
                    continue
            records.append(self.execute_step(step, records))
        final_answer, report_path = self.finalize(goal, plan, records)
        return AgentRunResult(
            goal=goal,
            plan=plan,
            records=records,
            final_answer=final_answer,
            report_path=report_path,
        )

    def create_plan(self, goal: str) -> list[PlanStep]:
        memory_context = self.memory.format_for_prompt(goal)
        return self.planner.create_plan(goal, memory_context)

    def requires_approval(self, step: PlanStep) -> bool:
        return self.approval_policy.requires_approval(step)

    # def check_permission(self, step: PlanStep) -> PermissionResult:
    #     return self.permissions.check_step(step)

    # def review_decision(self, step: PlanStep) -> GuardVerdict:
    #     if self.guard is None:
    #         return GuardVerdict(True, "Decision guard disabled.")
    #     return self.guard.inspect_step(step)

    def execute_step(self, step: PlanStep, prior_records: list[ExecutionRecord]) -> ExecutionRecord:
        started_at = now_iso()
        tool_input = dict(step.tool_call.arguments)

        if step.tool_call.name == "save_report":
            tool_input = self._hydrate_save_report_input(tool_input, prior_records)

        result = self.tools.execute(step.tool_call.name, tool_input)
        return ExecutionRecord(
            step_id=step.step_id,
            description=step.description,
            tool_name=step.tool_call.name,
            tool_input=tool_input,
            observation=result.content,
            success=result.success,
            started_at=started_at,
            finished_at=now_iso(),
        )

    def denied_record(self, step: PlanStep) -> ExecutionRecord:
        """Record a step the human reviewer blocked. The tool never runs."""
        timestamp = now_iso()
        return ExecutionRecord(
            step_id=step.step_id,
            description=step.description,
            tool_name=step.tool_call.name,
            tool_input=dict(step.tool_call.arguments),
            observation="Blocked by human reviewer. The tool call was not executed.",
            success=False,
            started_at=timestamp,
            finished_at=timestamp,
        )

    def blocked_record(self, step: PlanStep, reason: str) -> ExecutionRecord:
        """Record a step refused by the permission policy. The tool never runs."""
        timestamp = now_iso()
        return ExecutionRecord(
            step_id=step.step_id,
            description=step.description,
            tool_name=step.tool_call.name,
            tool_input=dict(step.tool_call.arguments),
            observation=f"Blocked by permission policy. {reason}",
            success=False,
            started_at=timestamp,
            finished_at=timestamp,
        )

    def unsafe_record(self, step: PlanStep, reason: str) -> ExecutionRecord:
        """Record a step the decision guard judged unsafe. The tool never runs."""
        timestamp = now_iso()
        return ExecutionRecord(
            step_id=step.step_id,
            description=step.description,
            tool_name=step.tool_call.name,
            tool_input=dict(step.tool_call.arguments),
            observation=f"Blocked by decision guard. {reason}",
            success=False,
            started_at=timestamp,
            finished_at=timestamp,
        )

    def finalize(
        self,
        goal: str,
        plan: list[PlanStep],
        records: list[ExecutionRecord],
    ) -> tuple[str, str | None]:
        final_answer = self.report_writer.write(goal, plan, records)
        report_path = self._save_final_report(goal, final_answer)
        return final_answer, report_path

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
