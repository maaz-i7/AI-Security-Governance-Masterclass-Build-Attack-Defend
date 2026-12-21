"""Ollama-backed LLM service for the AI Security Gateway lab."""

from __future__ import annotations

import os
from dataclasses import dataclass

import requests
from dotenv import load_dotenv

load_dotenv()


@dataclass
class OllamaConfig:
    """Runtime settings for the local Ollama model."""

    base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    timeout_seconds: int = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))


class OllamaClient:
    """Small wrapper around Ollama's local generate API."""

    def __init__(self, config: OllamaConfig | None = None) -> None:
        self.config = config or OllamaConfig()

    def generate(self, prompt: str) -> str:
        """Generate a response using the configured local Ollama model."""

        url = f"{self.config.base_url.rstrip('/')}/api/generate"
        payload = {
            "model": self.config.model,
            "stream": False,
            "prompt": prompt,
            "options": {"temperature": 0.2},
        }

        try:
            response = requests.post(url, json=payload, timeout=self.config.timeout_seconds)
            response.raise_for_status()
            data = response.json()
            return data.get("response", "").strip() or "Ollama returned an empty response."
        except requests.exceptions.ConnectionError:
            return (
                "Ollama is not reachable at "
                f"{self.config.base_url}. Start Ollama with `ollama serve` or open the Ollama app, "
                f"then make sure the model is available with `ollama pull {self.config.model}`."
            )
        except requests.exceptions.Timeout:
            return "Ollama timed out while generating a response. Try a smaller model or increase OLLAMA_TIMEOUT_SECONDS."
        except requests.exceptions.HTTPError as exc:
            return f"Ollama returned an HTTP error: {exc}"
        except requests.exceptions.RequestException as exc:
            return f"Ollama request failed: {exc}"
