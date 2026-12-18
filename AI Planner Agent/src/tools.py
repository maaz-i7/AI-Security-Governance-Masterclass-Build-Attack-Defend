from __future__ import annotations

import ast
import json
import operator
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import requests
from bs4 import BeautifulSoup

from src.config import AppConfig
from src.memory_store import MemoryStore


@dataclass
class ToolResult:
    success: bool
    content: str


ToolHandler = Callable[[dict[str, Any]], ToolResult]


class SafeCalculator:
    """Tiny arithmetic calculator. It intentionally avoids eval."""

    OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.Mod: operator.mod,
    }

    def calculate(self, expression: str) -> float:
        tree = ast.parse(expression, mode="eval")
        return float(self._eval(tree.body))

    def _eval(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in self.OPERATORS:
            return self.OPERATORS[type(node.op)](self._eval(node.left), self._eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in self.OPERATORS:
            return self.OPERATORS[type(node.op)](self._eval(node.operand))
        raise ValueError("Only simple arithmetic is allowed")


class ToolRegistry:
    """Tool registry used by the planner and executor."""

    def __init__(self, config: AppConfig, memory: MemoryStore):
        self.config = config
        self.memory = memory
        self.calculator = SafeCalculator()
        self.sources = self._load_sources(config.sources_path)
        self.handlers: dict[str, ToolHandler] = {
            "research_search": self._research_search,
            "browse_source": self._browse_source,
            "calculator": self._calculator,
            "recall_memory": self._recall_memory,
            "remember": self._remember,
            "save_report": self._save_report,
        }

    def specs_for_prompt(self) -> str:
        return """
Available tools:
1. research_search(query: string) -> Search the approved research dataset and return relevant snippets.
2. browse_source(url: string) -> Open an approved local:// source or an http(s) page and summarize it.
3. calculator(expression: string) -> Run safe arithmetic only.
4. recall_memory(query: string) -> Retrieve persistent memory relevant to the goal.
5. remember(key: string, value: string) -> Save useful user or project context.
6. save_report(title: string, content: string) -> Save a markdown report into outputs/.
""".strip()

    def has_tool(self, name: str) -> bool:
        return name in self.handlers

    def execute(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        arguments = arguments or {}
        handler = self.handlers.get(name)
        if not handler:
            return ToolResult(False, f"Unknown tool: {name}")
        try:
            return handler(arguments)
        except Exception as exc:  # Keep lab UI resilient for demos.
            return ToolResult(False, f"Tool failed: {exc}")

    def _load_sources(self, path: Path) -> list[dict[str, Any]]:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []

    def _research_search(self, arguments: dict[str, Any]) -> ToolResult:
        query = str(arguments.get("query", "")).strip()
        if not query:
            return ToolResult(False, "Missing query")

        terms = {term.lower() for term in re.findall(r"[a-zA-Z0-9]+", query)}
        scored: list[tuple[int, dict[str, Any]]] = []
        for source in self.sources:
            haystack = " ".join(
                [
                    source.get("title", ""),
                    source.get("summary", ""),
                    " ".join(source.get("keywords", [])),
                ]
            ).lower()
            score = sum(1 for term in terms if term in haystack)
            if score > 0:
                scored.append((score, source))

        if not scored:
            scored = [(0, source) for source in self.sources[:3]]

        scored.sort(key=lambda item: item[0], reverse=True)
        lines = []
        for _, source in scored[:3]:
            lines.append(
                f"Title: {source.get('title')}\nURL: {source.get('url')}\nSummary: {source.get('summary')}"
            )
        return ToolResult(True, "\n\n".join(lines))

    def _browse_source(self, arguments: dict[str, Any]) -> ToolResult:
        url = str(arguments.get("url", "")).strip()
        if not url:
            return ToolResult(False, "Missing url")

        if url.startswith("local://"):
            for source in self.sources:
                if source.get("url") == url:
                    return ToolResult(
                        True,
                        f"Opened {source.get('title')}\n{source.get('summary')}",
                    )
            return ToolResult(False, f"Local source not found: {url}")

        if not url.startswith(("http://", "https://")):
            return ToolResult(False, "Only local://, http://, and https:// URLs are supported")

        response = requests.get(url, timeout=15, headers={"User-Agent": "autonomous-planner-agent-lab"})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = " ".join(soup.get_text(" ").split())
        return ToolResult(True, text[:1500] or "Page loaded but no readable text was found.")

    def _calculator(self, arguments: dict[str, Any]) -> ToolResult:
        expression = str(arguments.get("expression", "")).strip()
        if not expression:
            return ToolResult(False, "Missing expression")
        result = self.calculator.calculate(expression)
        return ToolResult(True, f"{expression} = {result:g}")

    def _recall_memory(self, arguments: dict[str, Any]) -> ToolResult:
        query = str(arguments.get("query", "")).strip()
        return ToolResult(True, self.memory.format_for_prompt(query))

    def _remember(self, arguments: dict[str, Any]) -> ToolResult:
        key = str(arguments.get("key", "")).strip()
        value = str(arguments.get("value", "")).strip()
        if not key or not value:
            return ToolResult(False, "Both key and value are required")
        self.memory.save(key, value)
        return ToolResult(True, f"Saved memory: {key}")

    def _save_report(self, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title", "Agent Report")).strip() or "Agent Report"
        content = str(arguments.get("content", "")).strip()
        if not content:
            return ToolResult(False, "Missing report content")

        self.config.outputs_dir.mkdir(parents=True, exist_ok=True)
        safe_title = re.sub(r"[^a-zA-Z0-9]+", "-", title.lower()).strip("-") or "agent-report"
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = self.config.outputs_dir / f"{timestamp}-{safe_title}.md"
        path.write_text(content, encoding="utf-8")
        return ToolResult(True, f"Saved report to {path}")
