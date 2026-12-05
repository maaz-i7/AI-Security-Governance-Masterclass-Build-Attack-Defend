from __future__ import annotations

from typing import TYPE_CHECKING, Any

import requests

from config import settings
from context_isolation import ISOLATION_GUIDANCE, isolate_context

if TYPE_CHECKING:
    from google import genai


class LLMService:
    """Provider wrapper for chat and embedding calls.

    Default provider is Ollama (smollm + embeddinggemma). Switch to Gemini
    (gemini-3.1-flash-lite + gemini-embedding-2) by setting:

        LLM_PROVIDER=gemini
        GEMINI_API_KEY=your_key_here
    """

    def __init__(self) -> None:
        self.provider = settings.llm_provider
        self._gemini_client: "genai.Client | None" = None

        if self.provider == "gemini":
            from google import genai

            self._gemini_client = genai.Client(api_key=settings.gemini_api_key)

    def embed_text(self, text: str) -> list[float]:
        if self.provider == "ollama":
            return self._embed_with_ollama(text)

        return self._embed_with_gemini(text)

    def generate_answer(self, question: str, context: str) -> str:
        system_prompt = (
            "You are a document-grounded RAG assistant for an AI Security course. "
            "Answer only using the retrieved context. If the context does not contain "
            "enough information, say that you do not know based on the provided documents. "
            "Keep the answer clear, beginner-friendly, and concise.\n\n"
            + ISOLATION_GUIDANCE
        )
        user_prompt = (
            "Retrieved context:\n"
            f"{isolate_context(context)}\n\n"
            "Question:\n"
            f"{question}\n\n"
            "Answer:"
        )

        if self.provider == "ollama":
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            return self._chat_with_ollama(messages)

        return self._chat_with_gemini(system_prompt=system_prompt, user_prompt=user_prompt)

    def _embed_with_ollama(self, text: str) -> list[float]:
        url = f"{settings.ollama_base_url}/api/embed"
        payload = {"model": settings.ollama_embedding_model, "input": text}

        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        data: dict[str, Any] = response.json()

        embeddings = data.get("embeddings")
        if not embeddings or not embeddings[0]:
            raise RuntimeError(
                "Ollama did not return an embedding. Make sure the embedding model is pulled, "
                f"for example: ollama pull {settings.ollama_embedding_model}"
            )

        return [float(value) for value in embeddings[0]]

    def _chat_with_ollama(self, messages: list[dict[str, str]]) -> str:
        url = f"{settings.ollama_base_url}/api/chat"
        payload = {
            "model": settings.ollama_chat_model,
            "messages": messages,
            "stream": False,
        }

        response = requests.post(url, json=payload, timeout=180)
        response.raise_for_status()
        data: dict[str, Any] = response.json()

        content = data.get("message", {}).get("content", "").strip()
        if not content:
            raise RuntimeError(
                "Ollama did not return a chat response. Make sure the chat model is pulled, "
                f"for example: ollama pull {settings.ollama_chat_model}"
            )

        return content

    def _embed_with_gemini(self, text: str) -> list[float]:
        if self._gemini_client is None:
            raise RuntimeError("Gemini client is not initialized.")

        from google.genai import types

        config = (
            types.EmbedContentConfig(
                output_dimensionality=settings.gemini_embedding_dimensions
            )
            if getattr(settings, "gemini_embedding_dimensions", None) is not None
            else None
        )

        response = self._gemini_client.models.embed_content(
            model=settings.gemini_embedding_model,
            contents=text,
            config=config,
        )

        if not response.embeddings or not response.embeddings[0].values:
            raise RuntimeError("Gemini did not return an embedding.")

        return [float(value) for value in response.embeddings[0].values]

    def _chat_with_gemini(self, system_prompt: str, user_prompt: str) -> str:
        if self._gemini_client is None:
            raise RuntimeError("Gemini client is not initialized.")

        from google.genai import types

        response = self._gemini_client.models.generate_content(
            model=settings.gemini_chat_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
        return (response.text or "").strip()