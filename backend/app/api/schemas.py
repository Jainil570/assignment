from pydantic import BaseModel, Field, field_validator

from app.harness.decision import ClassifierOutcome, Finding, PolicyReference, SafetyReport


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    user_name: str | None = Field(default=None, max_length=80)
    context: str | None = Field(default=None, max_length=4000)

    @field_validator("message")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("message must not be blank")
        return v.strip()


class HealthResponse(BaseModel):
    status: str
    version: str
    llm_provider: str
    model: str | None
    mock_mode: bool
    knowledge_documents: int
    knowledge_chunks: int
    guardrail_rules: int


class InteractionSummary(BaseModel):
    id: str
    created_at: str
    mode: str
    channel: str
    user_name: str | None
    request: str
    decision: str
    risk_level: str
    primary_policy: str | None
    response_source: str | None


class InteractionDetail(BaseModel):
    id: str
    created_at: str
    mode: str
    channel: str
    user_name: str | None
    request: str
    context: str | None
    decision: str
    risk_level: str
    explanation: str
    response: str | None
    response_source: str | None
    policy_coverage: str
    relevant_policies: list[PolicyReference]
    findings: list[Finding]
    recommended_actions: list[str]
    clarifying_questions: list[str]
    classifier: ClassifierOutcome
    safety: SafetyReport
    provider: str
    model: str | None


class InteractionList(BaseModel):
    items: list[InteractionSummary]
    total: int


class OverviewResponse(BaseModel):
    total: int
    allowed: int
    warned: int
    blocked: int
    recent: list[InteractionSummary]


class PolicySummary(BaseModel):
    id: str
    title: str
    category: str
    kind: str
    owner: str | None
    summary: str
    last_updated: str
    status: str
    enforced_clauses: int


class KnowledgeDocument(BaseModel):
    id: str
    title: str
    category: str
    kind: str
    summary: str
    last_updated: str
    path: str
    chunks: int
    body: str


class KnowledgeHit(BaseModel):
    doc_id: str
    title: str
    section: str
    excerpt: str
    score: float


class KnowledgeResponse(BaseModel):
    documents: list[KnowledgeDocument]
    query: str | None = None
    results: list[KnowledgeHit] = []


def summarize(row: dict) -> InteractionSummary:
    policies = row["relevant_policies"]
    primary = next((p["title"] for p in policies if p["relevance"] != "context"), None)
    return InteractionSummary(
        id=row["id"], created_at=row["created_at"], mode=row["mode"], channel=row["channel"],
        user_name=row["user_name"], request=row["request"], decision=row["decision"],
        risk_level=row["risk_level"], primary_policy=primary, response_source=row["response_source"],
    )
