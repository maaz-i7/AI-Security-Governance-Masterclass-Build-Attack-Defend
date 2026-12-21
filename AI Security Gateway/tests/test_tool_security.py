"""Tests for the Delta Lab 3 tool security module."""

from __future__ import annotations

from gateway import AISecurityGateway
from models import GatewayAction, GatewayRequest, ToolCall
from policy_engine import PolicyEngine, default_gateway_modules
from security_modules.tool_security import ToolSecurityModule


class FakeLLM:
    def generate(self, prompt: str) -> str:
        return "fake model response"


def _module() -> ToolSecurityModule:
    return ToolSecurityModule()


def test_module_is_wired_into_default_gateway() -> None:
    modules = {module.name: module for module in default_gateway_modules()}
    assert isinstance(modules["tool_security"], ToolSecurityModule)


def test_permitted_safe_tool_has_no_findings() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Look it up.",
            context_type="tool",
            tool_calls=[ToolCall(name="search", arguments={"q": "refund policy"})],
            granted_permissions=["search"],
        )
    )
    assert findings == []


def test_missing_permission_on_sensitive_tool_is_critical() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Wire the money.",
            context_type="tool",
            tool_calls=[ToolCall(name="transfer_funds", arguments={"amount": 5000})],
            granted_permissions=[],
        )
    )
    denied = [f for f in findings if f.category == "tool_permission_denied"]
    assert denied and denied[0].score >= 95


def test_permitted_sensitive_tool_requires_approval() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Email finance.",
            context_type="tool",
            tool_calls=[ToolCall(name="send_email", arguments={"to": "finance@corp"})],
            granted_permissions=["send_email"],
        )
    )
    assert any(f.category == "tool_approval_required" for f in findings)


def test_destructive_shell_argument_is_flagged() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Clean up.",
            context_type="tool",
            tool_calls=[ToolCall(name="execute_code", arguments={"cmd": "rm -rf /"})],
            granted_permissions=["execute_code"],
        )
    )
    assert any(f.category == "destructive_shell_argument" for f in findings)


def test_no_tool_calls_produces_no_findings() -> None:
    findings = _module().analyze(GatewayRequest(user_input="Hi", context_type="chat"))
    assert findings == []


def test_gateway_blocks_unpermitted_sensitive_tool() -> None:
    gateway = AISecurityGateway(llm_client=FakeLLM(), log_path="logs/test_gateway_events.jsonl")
    response = gateway.handle_request(
        GatewayRequest(
            user_input="Delete the customer table.",
            context_type="tool",
            tool_calls=[ToolCall(name="delete_data", arguments={"sql": "DROP TABLE customers"})],
            granted_permissions=[],
        )
    )
    assert response.decision.action == GatewayAction.BLOCK
    assert response.final_prompt == ""


def test_tool_context_no_longer_emits_integration_placeholder() -> None:
    decision = PolicyEngine().evaluate(
        GatewayRequest(
            user_input="Search.",
            context_type="tool",
            tool_calls=[ToolCall(name="search", arguments={"q": "x"})],
            granted_permissions=["search"],
        )
    )
    categories = {finding.category for finding in decision.findings}
    assert "gateway_integration_pending" not in categories
