from __future__ import annotations

import json
from typing import Any

import requests

from src.config import AppConfig


class LLMService:
    """Small provider wrapper so the lab can switch between Ollama and Gemini."""

    def __init__(self, config: AppConfig):
        self.config = config

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> str:
        provider = self.config.model_provider
        if provider == "gemini":
            return self._generate_gemini(system_prompt, user_prompt, temperature, json_mode)
        if provider == "ollama":
            return self._generate_ollama(system_prompt, user_prompt, temperature, json_mode)
        raise ValueError(f"Unsupported MODEL_PROVIDER: {provider}")

    def _generate_ollama(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        json_mode: bool,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.config.ollama_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {"temperature": temperature},
        }
        if json_mode:
            payload["format"] = "json"

        response = requests.post(
            f"{self.config.ollama_base_url}/api/chat",
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("message", {}).get("content", "").strip()

    def _generate_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        json_mode: bool,
    ) -> str:
        api_key = getattr(self.config, "gemini_api_key", None)
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when MODEL_PROVIDER=gemini")

        from google import genai
        from google.genai import types

        model = getattr(self.config, "gemini_model", "gemini-3.1-flash-lite")
        client = genai.Client(api_key=api_key)

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            response_mime_type="application/json" if json_mode else "text/plain",
        )

        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=config,
        )
        return (response.text or "").strip()


def extract_json_object(text: str) -> dict[str, Any]:
    """Best-effort JSON parser for local models that may add extra text."""
    text = text.strip()
    if not text:
        return {}

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}

    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
