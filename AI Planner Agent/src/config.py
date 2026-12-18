from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class AppConfig:
    project_root: Path = ROOT_DIR
    model_provider: str = os.getenv("MODEL_PROVIDER", "ollama").strip().lower()
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    max_steps: int = int(os.getenv("AGENT_MAX_STEPS", "6"))
    allow_web: bool = os.getenv("AGENT_ALLOW_WEB", "false").lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    deterministic_fallback: bool = os.getenv("USE_DETERMINISTIC_FALLBACK", "true").lower() in {
        "1",
        "true",
        "yes",
        "y",
    }

    @property
    def memory_path(self) -> Path:
        return self.project_root / "data" / "memory.json"

    @property
    def sources_path(self) -> Path:
        return self.project_root / "data" / "approved_sources.json"

    @property
    def outputs_dir(self) -> Path:
        return self.project_root / "outputs"

    @property
    def active_model_name(self) -> str:
        if self.model_provider == "gemini":
            return self.gemini_model
        return self.ollama_model


def get_config() -> AppConfig:
    return AppConfig()
