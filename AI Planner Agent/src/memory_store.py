from __future__ import annotations

import json
from pathlib import Path


class MemoryStore:
    """Simple persistent memory for the lab using a local JSON file."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")

    def all(self) -> dict[str, str]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def save(self, key: str, value: str) -> None:
        data = self.all()
        data[key] = value
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def search(self, query: str, limit: int = 5) -> list[tuple[str, str]]:
        query_terms = {term.lower() for term in query.split() if term.strip()}
        matches: list[tuple[str, str]] = []
        for key, value in self.all().items():
            haystack = f"{key} {value}".lower()
            if not query_terms or any(term in haystack for term in query_terms):
                matches.append((key, value))
        return matches[:limit]

    def format_for_prompt(self, query: str) -> str:
        matches = self.search(query)
        if not matches:
            return "No relevant memory found."
        return "\n".join(f"- {key}: {value}" for key, value in matches)
