"""Typed decision model shared by every harness layer, the API and the MCP server."""

from enum import Enum

from pydantic import BaseModel, Field


class Decision(str, Enum):
    ALLOW = "ALLOW"
    WARN = "WARN"
    BLOCK = "BLOCK"

    @property
    def rank(self) -> int:
        return {"ALLOW": 0, "WARN": 1, "BLOCK": 2}[self.value]


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @property
    def rank(self) -> int:
        return {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}[self.value]


class PolicyReference(BaseModel):
    """A pointer to real text in the knowledge base. Never constructed from LLM output alone."""

    doc_id: str
    title: str
    section: str
    excerpt: str
    clause: str | None = None  # the exact sentence a rule enforces, when applicable
    relevance: str = "context"  # violated | requires_attention | context
    score: float | None = None


class Finding(BaseModel):
    rule_id: str
    title: str
    source: str  # deterministic | classifier | safety
    decision: Decision
    risk_level: RiskLevel
    explanation: str
    references: list[PolicyReference] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    clarifying_question: str | None = None


class ClassifierOutcome(BaseModel):
    status: str  # not_needed | completed | mock | failed
    detail: str
    decision: Decision | None = None


class SafetyReport(BaseModel):
    redactions: list[str] = Field(default_factory=list)  # kinds of sensitive data removed, never values

    @property
    def redacted(self) -> bool:
        return bool(self.redactions)


class Evaluation(BaseModel):
    """Output of the guardrail pipeline. The backend's decision is final; the LLM only phrases it."""

    evaluation_id: str
    decision: Decision
    risk_level: RiskLevel
    explanation: str
    policy_coverage: str  # matched | context_only | unknown
    findings: list[Finding]
    relevant_policies: list[PolicyReference]
    recommended_actions: list[str]
    clarifying_questions: list[str]
    classifier: ClassifierOutcome
    safety: SafetyReport
    signals: list[str] = Field(default_factory=list)


class ReconResult(BaseModel):
    """Full harness output for one request (evaluation + generated response)."""

    evaluation_id: str
    decision: Decision
    risk_level: RiskLevel
    response: str | None
    response_source: str  # llm | mock | fallback | none
    explanation: str
    policy_coverage: str
    relevant_policies: list[PolicyReference]
    recommended_actions: list[str]
    clarifying_questions: list[str]
    findings: list[Finding]
    classifier: ClassifierOutcome
    safety: SafetyReport
    provider: str
    model: str | None
