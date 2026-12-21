"""Main AI Security Gateway pipeline."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from llm_service import OllamaClient
from models import GatewayAction, GatewayRequest, GatewayResponse
from policy_engine import PolicyEngine


class LLMClient(Protocol):
    """Protocol used to make the gateway easy to test."""

    def generate(self, prompt: str) -> str:
        """Generate a model response from an approved prompt."""


class AISecurityGateway:
    """Coordinates policy evaluation, decisioning, logging, and LLM calls."""

    def __init__(
        self,
        policy_engine: PolicyEngine | None = None,
        llm_client: LLMClient | None = None,
        log_path: str | Path = "logs/gateway_events.jsonl",
    ) -> None:
        self.policy_engine = policy_engine or PolicyEngine()
        self.llm_client = llm_client or OllamaClient()
        self.log_path = Path(log_path)

    def handle_request(self, request: GatewayRequest) -> GatewayResponse:
        """Process one user request through the full gateway pipeline."""

        decision = self.policy_engine.evaluate(request)
        final_prompt = self._build_approved_prompt(request)

        if decision.action == GatewayAction.BLOCK:
            assistant_response = (
                "Request blocked by the AI Security Gateway. "
                "The request matched a critical policy condition and was not sent to the model."
            )
            final_prompt = ""
        elif decision.action == GatewayAction.REVIEW:
            assistant_response = (
                "Request requires human review before execution. "
                "The gateway detected elevated risk and paused the workflow."
            )
            final_prompt = ""
        else:
            assistant_response = self.llm_client.generate(final_prompt)

        response = GatewayResponse(
            request=request,
            decision=decision,
            assistant_response=assistant_response,
            final_prompt=final_prompt,
        )
        self._log_event(response)
        return response

    def _build_approved_prompt(self, request: GatewayRequest) -> str:
        """Create the prompt that is sent to Ollama only after allow decision."""

        return (
            "The AI Security Gateway approved the following user request.\n\n"
            f"Context type: {request.context_type}\n"
            f"Requested action: {request.requested_action}\n\n"
            f"User request:\n{request.user_input}"
        )

    def _log_event(self, response: GatewayResponse) -> None:
        """Append one gateway event to a local JSONL audit log."""

        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        event = response.to_dict()
        event["timestamp"] = datetime.now(UTC).isoformat()

        with self.log_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(event, ensure_ascii=False) + "\n")
