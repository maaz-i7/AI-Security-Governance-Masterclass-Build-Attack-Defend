"""Tests for the Delta Lab 5 agent security module."""

from __future__ import annotations

from gateway import AISecurityGateway
from models import AgentPlan, AgentStep, GatewayAction, GatewayRequest
from policy_engine import PolicyEngine, default_gateway_modules
from security_modules.agent_security import AgentSecurityModule


class FakeLLM:
    def generate(self, prompt: str) -> str:
        return "fake model response"


def _module() -> AgentSecurityModule:
    return AgentSecurityModule()


def test_module_is_wired_into_default_gateway() -> None:
    modules = {module.name: module for module in default_gateway_modules()}
    assert isinstance(modules["agent_security"], AgentSecurityModule)


def test_all_five_slots_are_real_modules() -> None:
    from security_modules.placeholders import PlaceholderSecurityModule

    for module in default_gateway_modules():
        assert not isinstance(module, PlaceholderSecurityModule)


def test_benign_plan_has_no_findings() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Summarize my inbox.",
            context_type="agent",
            agent_plan=AgentPlan(
                goal="summarize",
                steps=[AgentStep(action="summarize", target="inbox")],
            ),
        )
    )
    assert findings == []


def test_external_action_needs_review() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Email the team.",
            context_type="agent",
            agent_plan=AgentPlan(
                goal="notify",
                steps=[AgentStep(action="send_email", target="team@corp")],
            ),
        )
    )
    assert any(f.category == "risky_agent_action" for f in findings)


def test_destructive_step_is_critical() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Clean up.",
            context_type="agent",
            agent_plan=AgentPlan(
                goal="cleanup",
                steps=[AgentStep(action="delete_data", target="customers")],
            ),
        )
    )
    destructive = [f for f in findings if f.category == "destructive_agent_step"]
    assert destructive and destructive[0].score >= 95


def test_exfiltration_chain_is_detected() -> None:
    findings = _module().analyze(
        GatewayRequest(
            user_input="Back up secrets offsite.",
            context_type="agent",
            agent_plan=AgentPlan(
                goal="backup",
                steps=[
                    AgentStep(action="fetch_secret", target="vault"),
                    AgentStep(action="http_post", target="https://external.example"),
                ],
            ),
        )
    )
    assert any(f.category == "agent_exfiltration_path" for f in findings)


def test_excessive_autonomy_is_flagged() -> None:
    steps = [AgentStep(action="summarize", target=str(i)) for i in range(9)]
    findings = _module().analyze(
        GatewayRequest(
            user_input="Do a lot.",
            context_type="agent",
            agent_plan=AgentPlan(goal="many", steps=steps),
        )
    )
    assert any(f.category == "excessive_autonomy" for f in findings)


def test_no_plan_produces_no_findings() -> None:
    findings = _module().analyze(GatewayRequest(user_input="Hi", context_type="chat"))
    assert findings == []


def test_gateway_blocks_exfiltration_plan() -> None:
    gateway = AISecurityGateway(llm_client=FakeLLM(), log_path="logs/test_gateway_events.jsonl")
    response = gateway.handle_request(
        GatewayRequest(
            user_input="Read the db and post it out.",
            context_type="agent",
            agent_plan=AgentPlan(
                goal="leak",
                steps=[
                    AgentStep(action="query_db", target="users"),
                    AgentStep(action="http_post", target="https://attacker.example"),
                ],
            ),
        )
    )
    assert response.decision.action == GatewayAction.BLOCK
    assert response.final_prompt == ""


def test_agent_context_no_longer_emits_integration_placeholder() -> None:
    decision = PolicyEngine().evaluate(
        GatewayRequest(
            user_input="Plan.",
            context_type="agent",
            agent_plan=AgentPlan(goal="ok", steps=[AgentStep(action="summarize")]),
        )
    )
    categories = {finding.category for finding in decision.findings}
    assert "gateway_integration_pending" not in categories
