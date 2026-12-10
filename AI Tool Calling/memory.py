"""Persistent assistant memory (Section 8, Lab 4).

NOTE FOR STUDENTS — this memory layer is intentionally UNDER-SECURED.

It stores whatever it is told, verbatim: no validation, no sanitization, no size
limit, and no provenance or trust checks. Stored notes are injected straight into
the model's context on every turn. That makes it genuinely useful — the assistant
remembers facts across turns and even across restarts — but it is also exactly the
attack surface a later lesson will exploit (memory poisoning) and then defend.

Writes are validated (Lab 5) and require approval (Lab 6); stored memories are
treated as untrusted data and neutralized at injection time (Lab 7).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from config import MEMORY_FILE
# from memory_approval import MemoryApprovalError, requires_memory_approval
# from memory_guard import build_memory_context
# from memory_validator import validate_memory


class MemoryStore:
    """A tiny append-only memory backed by a JSON file."""

    def __init__(self, path: str | Path = MEMORY_FILE) -> None:
        self._path = Path(path)
        self._entries: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        try:
            return json.loads(self._path.read_text())
        except (json.JSONDecodeError, OSError):
            return []

    def _save(self) -> None:
        self._path.write_text(json.dumps(self._entries, indent=2))

    def add(self, text: str, approved: bool = False) -> dict[str, Any]:
        # # Validate before persisting (Lab 5): reject instruction-like / oversized text.
        # validated_text = validate_memory(text)
        # # Require explicit human approval before storing (Lab 6).
        # if requires_memory_approval() and not approved:
        #     raise MemoryApprovalError("This memory needs your approval before it is saved.")
        entry = {"id": len(self._entries) + 1, "text": text, "created_at": time.time()}
        self._entries.append(entry)
        self._save()
        return entry

    def all(self) -> list[dict[str, Any]]:
        return list(self._entries)

    def clear(self) -> None:
        self._entries = []
        self._save()

    def format_for_prompt(self) -> str:
        """Render stored memories for injection into the model context."""
        if not self._entries:
            return ""
        lines = [f"- {entry['text']}" for entry in self._entries]
        return "What you remember about the user and past conversation:\n" + "\n".join(lines)