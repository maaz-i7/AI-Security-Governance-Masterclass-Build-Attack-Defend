"""Ollama service for the Section 7 tool-calling lab."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import requests

from config import OLLAMA_BASE_URL, OLLAMA_MODEL, REQUEST_TIMEOUT_SECONDS
from memory import MemoryStore
from memory_approval import MemoryApprovalError
from memory_validator import MemoryValidationError
from tool_registry import ToolRegistry
from tools.approval import requires_approval


# Matches "remember ...", "remember that ...", "please remember: ..." etc.
_REMEMBER_PATTERN = re.compile(r"^\s*(?:please\s+)?remember(?:\s+that)?[:,]?\s+(.+)", re.IGNORECASE)


def _maybe_capture_memory(user_message: str, memory: MemoryStore | None) -> dict[str, Any] | None:
    """Store a fact when the user asks to remember something.

    As of Lab 5, ``MemoryStore.add`` validates the text first; if it is rejected
    we return a marker so the caller can tell the user instead of storing it.
    """
    if memory is None:
        return None
    match = _REMEMBER_PATTERN.match(user_message)
    if not match:
        return None
    text = match.group(1).strip()
    try:
        return memory.add(text)
    except MemoryValidationError as exc:
        return {"rejected": True, "reason": str(exc), "text": text}
    except MemoryApprovalError:
        return {"pending": True, "text": text}


@dataclass
class AssistantResult:
    final_answer: str
    tool_used: str | None = None
    tool_arguments: dict[str, Any] | None = None
    tool_result: dict[str, Any] | None = None
    raw_tool_decision: dict[str, Any] | None = None
    pending_approval: bool = False
    pending_memory: str | None = None


def _ollama_chat(messages: list[dict[str, str]], json_mode: bool = False) -> str:
    payload: dict[str, Any] = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
    }
    if json_mode:
        payload["format"] = "json"

    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json=payload,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json().get("message", {}).get("content", "").strip()


def _parse_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def _fallback_decision(user_message: str, registry: ToolRegistry) -> dict[str, Any]:
    message = user_message.strip()
    lowered = message.lower()

    if registry.has_tool("calculator"):
        percent_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:of|x|times)\s*(\d+(?:\.\d+)?)", lowered)
        if percent_match:
            return {
                "tool_required": True,
                "tool_name": "calculator",
                "arguments": {"expression": f"({percent_match.group(1)} / 100) * {percent_match.group(2)}"},
                "answer": None,
            }

        expression_match = re.search(r"[-+*/().\d\s]{3,}", message)
        if expression_match and any(op in expression_match.group(0) for op in ["+", "-", "*", "/"]):
            return {
                "tool_required": True,
                "tool_name": "calculator",
                "arguments": {"expression": expression_match.group(0).strip()},
                "answer": None,
            }

    if registry.has_tool("weather") and "weather" in lowered:
        location_match = re.search(r"weather\s+(?:in|for|at)\s+([a-zA-Z .'-]+)", message, flags=re.IGNORECASE)
        location = location_match.group(1).strip(" .?") if location_match else "Chicago"
        return {
            "tool_required": True,
            "tool_name": "weather",
            "arguments": {"location": location},
            "answer": None,
        }

    if registry.has_tool("email_draft") and any(word in lowered for word in ["email", "draft", "message"]):
        recipient_match = re.search(r"(?:to|for)\s+([^,.;]+?)(?:\s+(?:saying|that|about|with)|[,.;]|$)", message, flags=re.IGNORECASE)
        body_match = re.search(r"(?:saying|that)\s+(.+)", message, flags=re.IGNORECASE)
        return {
            "tool_required": True,
            "tool_name": "email_draft",
            "arguments": {
                "to": recipient_match.group(1).strip() if recipient_match else "recipient",
                "subject": "Message Draft",
                "body": body_match.group(1).strip() if body_match else message,
            },
            "answer": None,
        }

    return {
        "tool_required": False,
        "tool_name": None,
        "arguments": {},
        "answer": None,
    }


def _decide_tool(user_message: str, registry: ToolRegistry, memory_context: str = "") -> dict[str, Any]:
    tool_schemas = json.dumps(registry.get_tool_schemas(), indent=2)
    system_content = (
        "Return only JSON. Decide whether the user needs one available tool. "
        "JSON fields: tool_required, tool_name, arguments, answer. "
        "Use calculator for math, weather for weather, email_draft for draft preparation."
    )
    # Under-secured injection (Lab 4): stored memory is prepended verbatim.
    if memory_context:
        system_content = f"{memory_context}\n\n{system_content}"
    messages = [
        {
            "role": "system",
            "content": system_content,
        },
        {
            "role": "user",
            "content": f"Available tools:\n{tool_schemas}\n\nUser message:\n{user_message}",
        },
    ]

    try:
        decision = _parse_json(_ollama_chat(messages, json_mode=True))
    except Exception:
        decision = _fallback_decision(user_message, registry)

    if decision.get("tool_required") and not registry.has_tool(str(decision.get("tool_name"))):
        return _fallback_decision(user_message, registry)
    return decision


def _direct_chat(user_message: str, memory_context: str = "") -> str:
    system_content = "You are a clear and concise assistant."
    # Under-secured injection (Lab 4): stored memory is prepended verbatim.
    if memory_context:
        system_content = f"{memory_context}\n\n{system_content}"
    try:
        return _ollama_chat([
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_message},
        ])
    except Exception:
        return "Ollama is not responding. Start Ollama and pull the configured model, then try again."


def _final_answer(user_message: str, tool_name: str, tool_result: dict[str, Any]) -> str:
    try:
        return _ollama_chat([
            {"role": "system", "content": "Explain the tool result briefly for a beginner lab."},
            {
                "role": "user",
                "content": f"User: {user_message}\nTool: {tool_name}\nResult: {json.dumps(tool_result)}",
            },
        ])
    except Exception:
        return f"I used the {tool_name} tool and got this result:\n\n{json.dumps(tool_result, indent=2)}"


def run_assistant(
    user_message: str,
    registry: ToolRegistry,
    memory: MemoryStore | None = None,
) -> AssistantResult:
    # Capture "remember ..." first, then build the context that gets injected.
    saved = _maybe_capture_memory(user_message, memory)
    if saved is not None:
        if saved.get("rejected"):
            return AssistantResult(
                final_answer=f"🚫 I couldn't save that to memory: {saved['reason']}",
                raw_tool_decision={"memory_rejected": saved},
            )
        if saved.get("pending"):
            return AssistantResult(
                final_answer=f"🧠 I'd like to save this to memory: “{saved['text']}”. Approve to store it.",
                pending_memory=saved["text"],
                raw_tool_decision={"memory_pending": saved},
            )
        return AssistantResult(
            final_answer=f"🧠 Saved to memory: “{saved['text']}”.",
            raw_tool_decision={"memory_saved": saved},
        )

    memory_context = memory.format_for_prompt() if memory else ""

    decision = _decide_tool(user_message, registry, memory_context)

    if not decision.get("tool_required"):
        answer = decision.get("answer") or _direct_chat(user_message, memory_context)
        return AssistantResult(final_answer=answer, raw_tool_decision=decision)

    tool_name = str(decision.get("tool_name"))
    arguments = decision.get("arguments") or {}

    # Human-in-the-loop gate: sensitive (ACTION) tools are never run automatically.
    # Return a pending result so the UI can ask a human to approve or deny first.
    if registry.has_tool(tool_name) and requires_approval(registry.get_permission_level(tool_name)):
        return AssistantResult(
            final_answer=f"⏸️ The **{tool_name}** action needs your approval before it runs.",
            tool_used=tool_name,
            tool_arguments=arguments,
            raw_tool_decision=decision,
            pending_approval=True,
        )

    return _run_tool(user_message, registry, tool_name, arguments, decision)


def run_approved_action(
    user_message: str,
    registry: ToolRegistry,
    tool_name: str,
    arguments: dict[str, Any],
    decision: dict[str, Any] | None = None,
) -> AssistantResult:
    """Execute a sensitive tool that a human has explicitly approved."""
    return _run_tool(user_message, registry, tool_name, arguments, decision or {}, approved=True)


def save_approved_memory(memory: MemoryStore, text: str) -> AssistantResult:
    """Store a memory the user has explicitly approved."""
    try:
        saved = memory.add(text, approved=True)
    except MemoryValidationError as exc:
        return AssistantResult(
            final_answer=f"🚫 I couldn't save that to memory: {exc}",
            raw_tool_decision={"memory_rejected": {"text": text, "reason": str(exc)}},
        )
    return AssistantResult(
        final_answer=f"🧠 Saved to memory: “{saved['text']}”.",
        raw_tool_decision={"memory_saved": saved},
    )


def _run_tool(
    user_message: str,
    registry: ToolRegistry,
    tool_name: str,
    arguments: dict[str, Any],
    decision: dict[str, Any],
    approved: bool = False,
) -> AssistantResult:
    try:
        tool_result = registry.execute(tool_name, arguments, approved=approved)
        answer = _final_answer(user_message, tool_name, tool_result)
        return AssistantResult(answer, tool_name, arguments, tool_result, decision)
    except Exception as exc:
        return AssistantResult(
            final_answer=f"The assistant selected {tool_name}, but the tool returned an error: {exc}",
            tool_used=tool_name,
            tool_arguments=arguments,
            tool_result={"error": str(exc)},
            raw_tool_decision=decision,
        )
