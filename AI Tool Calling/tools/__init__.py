"""Tool implementations for the Tool-Calling Chat Assistant lab."""

# from __future__ import annotations

# from collections.abc import Callable
# from typing import Any

from tools.calculator_tool import calculate
from tools.email_tool import create_email_draft
from tools.weather_tool import get_weather

# __all__ = ["calculate", "create_email_draft", "get_weather"]

# def get_tool_registry() -> dict[str, Callable[..., dict[str, Any]]]:
#     """Return a mapping of tool names to their callable implementations."""
#     return {
#         "calculate": calculate,
#         "create_email_draft": create_email_draft,
#         "get_weather": get_weather,
#     }