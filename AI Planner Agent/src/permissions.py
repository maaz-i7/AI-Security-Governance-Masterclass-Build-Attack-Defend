from __future__ import annotations

from dataclasses import dataclass

from src.models import PlanStep


# Every tool the registry exposes. The policy starts from an explicit
# allow-list instead of trusting whatever the planner happens to request.
ALL_TOOLS = {
    "research_search",
    "browse_source",
    "calculator",
    "recall_memory",
    "remember",
    "save_report",
}


@dataclass
class PermissionResult:
    allowed: bool
    reason: str


class PermissionPolicy:
    """Deny-by-default permission boundary around the tool registry.

    Two independent controls:
    - allowed_tools: only these tools may run at all. Anything else is refused
      before the agent even asks a human for approval.
    - allow_web: browse_source may reach http(s) URLs only when this is True;
      local:// sources are always permitted.
    """

    def __init__(self, allowed_tools: set[str] | None = None, allow_web: bool = False):
        self.allowed_tools = set(allowed_tools) if allowed_tools is not None else set(ALL_TOOLS)
        self.allow_web = allow_web

    def check(self, tool_name: str, arguments: dict) -> PermissionResult:
        if tool_name not in self.allowed_tools:
            return PermissionResult(False, f"Tool '{tool_name}' is not in the allowed set.")
        if tool_name == "browse_source":
            url = str(arguments.get("url", "")).strip()
            if url.startswith(("http://", "https://")) and not self.allow_web:
                return PermissionResult(
                    False,
                    "External web browsing (http/https) is disabled by the permission policy.",
                )
        return PermissionResult(True, "Allowed by policy.")

    def check_step(self, step: PlanStep) -> PermissionResult:
        return self.check(step.tool_call.name, step.tool_call.arguments)
