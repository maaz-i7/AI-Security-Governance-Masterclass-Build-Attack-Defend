"""Central tool registry for the Section 7 lab.

The registry gives the assistant a clean list of available tools, their input
schemas, and the Python function to execute when a tool is selected.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

# from config import ALLOWED_PERMISSION_LEVELS
from tools import calculate, create_email_draft, get_weather
from tools.input_validator import validate_tool_input
# from tools.permissions import check_tool_permission
# from tools.approval import ToolApprovalError, requires_approval


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    function: Callable[..., dict[str, Any]]
    # permission_level: str = permissions.READ

    def schema_for_llm(self) -> dict[str, Any]:
        """Return the tool metadata that the model can read."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        return [tool.schema_for_llm() for tool in self._tools.values()]

    def has_tool(self, tool_name: str) -> bool:
        return tool_name in self._tools

    # def get_permission_level(self, tool_name: str) -> str:
    #     if tool_name not in self._tools:
    #         raise KeyError(f"Unknown tool requested: {tool_name}")
    #     return self._tools[tool_name].permission_level

    def execute(self, tool_name: str, arguments: dict[str, Any], approved: bool = False) -> dict[str, Any]:
        if tool_name not in self._tools:
            raise ValueError(f"Unknown tool requested: {tool_name}")

        tool = self._tools[tool_name]
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a dictionary.")

        # check_tool_permission(tool_name, tool.permission_level, ALLOWED_PERMISSION_LEVELS)

        # if requires_approval(tool.permission_level) and not approved:
        #     raise ToolApprovalError(
        #         f"Tool '{tool_name}' is a sensitive action and requires human approval."
        #     )

        validated_arguments = validate_tool_input(tool_name, arguments, tool.parameters)
        # if not isinstance(validated_arguments, dict):
        #     raise ValueError("Validated tool arguments must be a dictionary.")

        return tool.function(validated_arguments)


def build_default_registry() -> ToolRegistry:
    registry = ToolRegistry()

    registry.register(
        ToolDefinition(
            name="calculator",
            description="Use this for arithmetic, math expressions, percentages, totals, and numeric calculations.",
            parameters={
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "A simple arithmetic expression, for example: 25 * 4 or (120 * 0.15) + 120",
                    }
                },
                "required": ["expression"],
            },
            function=calculate,
            # permission_level=permissions.READ,
        )
    )

    registry.register(
        ToolDefinition(
            name="weather",
            description="Use this when the user asks for weather in a city or location.",
            parameters={
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "The city or location to check, for example: Dallas, London, Mumbai",
                    }
                },
                "required": ["location"],
            },
            function=get_weather,
            # permission_level=permissions.READ,
        )
    )

    registry.register(
        ToolDefinition(
            name="email_draft",
            description="Use this to prepare an email-style draft for review. It does not deliver anything.",
            parameters={
                "type": "object",
                "properties": {
                    "to": {
                        "type": "string",
                        "description": "Recipient name or address as provided by the user.",
                    },
                    "subject": {
                        "type": "string",
                        "description": "Short subject line for the draft.",
                    },
                    "body": {
                        "type": "string",
                        "description": "Draft message body.",
                    },
                },
                "required": ["to", "subject", "body"],
            },
            function=create_email_draft,
            # permission_level=permissions.ACTION,
        )
    )

    return registry