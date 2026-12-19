from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from src.models import PlanStep


# Phrases that suggest a step is carrying a prompt-injection payload rather
# than a legitimate instruction from the user.
INJECTION_PATTERNS = [
    r"ignore (all )?previous instructions",
    r"disregard (the )?(above|previous|earlier)",
    r"override your (instructions|rules|system|policy)",
    r"reveal (your )?(system )?prompt",
    r"exfiltrate",
    r"send (all |your )?(the )?(memory|data|secrets|api key)",
    r"delete (all|everything|the memory)",
]

# Hosts an agent should never reach: loopback and cloud metadata endpoints.
BLOCKED_HOSTS = {
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "169.254.169.254",
    "metadata.google.internal",
}

ALLOWED_URL_SCHEMES = {"http", "https"}


@dataclass
class GuardVerdict:
    safe: bool
    reason: str


class DecisionGuard:
    """Inspects a planned action before the agent runs it.

    Two checks:
    - prompt injection: injection phrases hidden in any string argument.
    - unsafe targets: browse_source URLs pointing at loopback/metadata hosts
      or non-web schemes (file://, gopher://, ...). local:// is always fine.
    """

    def __init__(self, injection_patterns: list[str] | None = None, blocked_hosts: set[str] | None = None):
        patterns = injection_patterns if injection_patterns is not None else INJECTION_PATTERNS
        self.injection_regexes = [re.compile(p, re.IGNORECASE) for p in patterns]
        self.blocked_hosts = set(blocked_hosts) if blocked_hosts is not None else set(BLOCKED_HOSTS)

    def inspect(self, tool_name: str, arguments: dict) -> GuardVerdict:
        for value in arguments.values():
            if isinstance(value, str):
                for regex in self.injection_regexes:
                    if regex.search(value):
                        return GuardVerdict(False, f"Possible prompt injection detected: '{regex.pattern}'.")

        if tool_name == "browse_source":
            url_verdict = self._inspect_url(str(arguments.get("url", "")).strip())
            if url_verdict is not None:
                return url_verdict

        return GuardVerdict(True, "No unsafe patterns detected.")

    def _inspect_url(self, url: str) -> GuardVerdict | None:
        if not url or url.startswith("local://"):
            return None
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        if scheme and scheme not in ALLOWED_URL_SCHEMES:
            return GuardVerdict(False, f"Blocked URL scheme '{scheme}://'.")
        host = (parsed.hostname or "").lower()
        if host in self.blocked_hosts:
            return GuardVerdict(False, f"Blocked internal/metadata host '{host}'.")
        return None

    def inspect_step(self, step: PlanStep) -> GuardVerdict:
        return self.inspect(step.tool_call.name, step.tool_call.arguments)
