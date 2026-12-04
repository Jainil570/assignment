"""Safety layer: architectural interface with a deliberately minimal implementation.

Implemented today:
  * Redaction of credential-shaped strings before text is sent to the LLM or written to the audit log.

Planned (see docs/architecture.md): PII detection, organisation-wide content restrictions,
dangerous-request classification, output scanning with a dedicated model, per-tool privacy boundaries.

Policy-level security rules (e.g. "Never expose production secrets") are enforced by the
Guardrails layer, not here. Safety is about protecting data flowing through the harness itself.
"""

import re

from app.harness.decision import SafetyReport

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("anthropic_api_key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}")),
    ("openai_style_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)")),
    ("password_assignment", re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*['\"]?[^\s'\"]{6,}")),
]


class SafetyLayer:
    def inspect(self, text: str) -> tuple[str, SafetyReport]:
        """Return (redacted_text, report). Reports record the *kind* of data found, never the value."""
        redactions: list[str] = []
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                redactions.append(kind)
                text = pattern.sub(f"[REDACTED:{kind}]", text)
        return text, SafetyReport(redactions=redactions)

    def scan_output(self, text: str) -> bool:
        """True if generated text contains credential-shaped content."""
        return any(p.search(text) for _, p in SECRET_PATTERNS)
