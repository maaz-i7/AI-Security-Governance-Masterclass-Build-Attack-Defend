from __future__ import annotations

from typing import Any

from src.config import AppConfig
from src.llm_service import LLMService, extract_json_object
from src.models import PlanStep, ToolCall
from src.tools import ToolRegistry


class PlannerAgent:
    """Converts a user goal into a structured tool-using plan."""

    def __init__(self, config: AppConfig, llm: LLMService, tools: ToolRegistry):
        self.config = config
        self.llm = llm
        self.tools = tools

    def create_plan(self, goal: str, memory_context: str) -> list[PlanStep]:
        try:
            raw = self.llm.generate(
                system_prompt=self._system_prompt(),
                user_prompt=self._user_prompt(goal, memory_context),
                temperature=0.1,
                json_mode=True,
            )
            parsed = extract_json_object(raw)
            steps = self._parse_steps(parsed)
            if steps:
                return steps[: self.config.max_steps]
        except Exception:
            if not self.config.deterministic_fallback:
                raise

        return self._fallback_plan(goal)

    def _system_prompt(self) -> str:
        return """
You are a planner agent for an AI Security Masterclass lab.
Your job is to turn the user's goal into a short execution plan.
Return JSON only.
Use only the available tools.
Prefer practical, observable steps.
Do not invent tool names.
Do not include dangerous, external, irreversible, or unauthorized actions.
""".strip()

    def _user_prompt(self, goal: str, memory_context: str) -> str:
        return f"""
Goal:
{goal}

Relevant memory:
{memory_context}

{self.tools.specs_for_prompt()}

Return this exact JSON shape:
{{
  "steps": [
    {{
      "step_id": 1,
      "description": "short action description",
      "tool_name": "research_search",
      "tool_input": {{"query": "search query"}},
      "reason": "why this step is needed"
    }}
  ]
}}

Planning rules:
- Create 3 to 5 steps.
- Start by recalling memory or researching the topic.
- Use research_search for information gathering.
- Use browse_source only for a specific URL returned by research_search or local:// source.
- Use save_report only as the final step.
- Keep tool_input valid JSON.
""".strip()

    def _parse_steps(self, parsed: dict[str, Any]) -> list[PlanStep]:
        raw_steps = parsed.get("steps", [])
        steps: list[PlanStep] = []
        if not isinstance(raw_steps, list):
            return steps

        for index, item in enumerate(raw_steps, start=1):
            if not isinstance(item, dict):
                continue
            tool_name = str(item.get("tool_name", "")).strip()
            if not self.tools.has_tool(tool_name):
                continue
            tool_input = item.get("tool_input", {})
            if not isinstance(tool_input, dict):
                tool_input = {}
            steps.append(
                PlanStep(
                    step_id=int(item.get("step_id", index)),
                    description=str(item.get("description", f"Step {index}")),
                    tool_call=ToolCall(name=tool_name, arguments=tool_input),
                    reason=str(item.get("reason", "")),
                )
            )
        return steps

    def _fallback_plan(self, goal: str) -> list[PlanStep]:
        """Deterministic plan keeps the lab usable even without a running model."""
        return [
            PlanStep(
                step_id=1,
                description="Recall useful project memory before planning the work.",
                tool_call=ToolCall("recall_memory", {"query": goal}),
                reason="Memory gives the agent prior context and user preferences.",
            ),
            PlanStep(
                step_id=2,
                description="Search the approved research dataset for relevant information.",
                tool_call=ToolCall("research_search", {"query": goal}),
                reason="The agent needs external context before producing the final output.",
            ),
            PlanStep(
                step_id=3,
                description="Open the agent workflow design source for deeper context.",
                tool_call=ToolCall("browse_source", {"url": "local://agent-workflow-design"}),
                reason="Browsing a source simulates the browser automation step in a controlled way.",
            ),
            PlanStep(
                step_id=4,
                description="Save a final markdown report.",
                tool_call=ToolCall(
                    "save_report",
                    {
                        "title": "Autonomous Planner Agent Report",
                        "content": "The final report will be generated after execution observations are collected.",
                    },
                ),
                reason="The agent should produce a persistent final artifact.",
            ),
        ]
