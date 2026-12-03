"""Provider layer for the AI chat assistant lab.

The Streamlit app calls one function: get_assistant_response.
This file decides whether to use Ollama or Gemini.
"""

from __future__ import annotations

from typing import Literal

from google import genai
from google.genai import types
import requests

from config import AppConfig


ProviderName = Literal["ollama", "gemini"]


class LLMServiceError(RuntimeError):
    """Raised when the selected model provider cannot return a response."""


def _format_messages(system_prompt: str, chat_history: list[dict[str, str]]) -> list[dict[str, str]]:
    """Build the message list sent to the model provider."""
    return [{"role": "system", "content": system_prompt}, *chat_history]


def _format_gemini_contents(chat_history: list[dict[str, str]]) -> list[types.Content]:
    """Convert chat history into Gemini Content objects."""
    contents: list[types.Content] = []
    for msg in chat_history:
        role = msg.get("role", "user")
        gemini_role = "model" if role in ("assistant", "model") else "user"
        text = msg.get("content", "")
        contents.append(
            types.Content(
                role=gemini_role,
                parts=[types.Part.from_text(text=text)],
            )
        )
    return contents


def _call_ollama(config: AppConfig, chat_history: list[dict[str, str]]) -> str:
    """Call the local Ollama chat endpoint."""
    url = f"{config.ollama_base_url}/api/chat"
    payload = {
        "model": config.ollama_model,
        "messages": _format_messages(config.system_prompt, chat_history),
        "stream": False,
    }

    try:
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise LLMServiceError(
            "Could not reach Ollama. Make sure Ollama is running and the model is pulled. "
            f"Try: ollama pull {config.ollama_model}"
        ) from exc

    data = response.json()
    message = data.get("message", {})
    content = message.get("content", "").strip()

    if not content:
        raise LLMServiceError("Ollama returned an empty response.")

    return content


def _call_gemini(config: AppConfig, chat_history: list[dict[str, str]]) -> str:
    """Call Gemini using the official Google GenAI SDK."""
    if not config.gemini_api_key:
        raise LLMServiceError(
            "Gemini is selected, but GEMINI_API_KEY is missing. Add it to your .env file."
        )

    client = genai.Client(api_key=config.gemini_api_key)

    try:
        response = client.models.generate_content(
            model=config.gemini_model,
            contents=_format_gemini_contents(chat_history),
            config=types.GenerateContentConfig(
                system_instruction=config.system_prompt,
                temperature=0.3,
            ),
        )
    except Exception as exc:  # Gemini SDK raises several typed errors; keep lab beginner-friendly.
        raise LLMServiceError(f"Gemini request failed: {exc}") from exc

    content = response.text
    if not content:
        raise LLMServiceError("Gemini returned an empty response.")

    return content.strip()


def get_assistant_response(
    provider: ProviderName,
    config: AppConfig,
    chat_history: list[dict[str, str]],
) -> str:
    """Return the assistant response from the selected provider."""
    if provider == "gemini":
        return _call_gemini(config, chat_history)

    return _call_ollama(config, chat_history)