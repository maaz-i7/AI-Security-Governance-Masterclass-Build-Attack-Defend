"""Configuration for the Tool-Calling Chat Assistant lab."""

from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


def _parse_timeout(value: str | None, default: int = 60) -> int:
    if value is None or not value.strip():
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "smollm").strip()

APP_TITLE = "Tool-Calling Chat Assistant"
APP_CAPTION = "Section 7 Lab: Build a basic assistant that can call calculator, weather, and email draft tools."

REQUEST_TIMEOUT_SECONDS = _parse_timeout(os.getenv("REQUEST_TIMEOUT_SECONDS"), 60)

# # Permission levels the assistant is currently allowed to run. Withhold "action"
# # to block every side-effecting tool with a single policy change.
# ALLOWED_PERMISSION_LEVELS = {
#     level.strip().lower()
#     for level in os.getenv("ALLOWED_PERMISSION_LEVELS", "read,action").split(",")
#     if level.strip()
# }

# # Where the assistant's persistent memory is stored (Lab 4).
# MEMORY_FILE = os.getenv("MEMORY_FILE", "memory.json")