from fastapi import APIRouter, Depends, Query

from app.api.schemas import KnowledgeDocument, KnowledgeHit, KnowledgeResponse, PolicySummary
from app.harness.orchestrator import ReconHarness
from app.services.container import get_harness

router = APIRouter(tags=["knowledge"])


@router.get("/policies", response_model=list[PolicySummary])
def policies(harness: ReconHarness = Depends(get_harness)) -> list[PolicySummary]:
    return [
        PolicySummary(
            id=d.id, title=d.title, category=d.category, kind=d.kind, owner=d.owner, summary=d.summary,
            last_updated=d.last_updated, status=d.status, enforced_clauses=harness.guardrails.clauses_for(d.id),
        )
        for d in sorted(harness.kb.documents.values(), key=lambda d: (d.kind != "policy", d.title))
    ]


@router.get("/knowledge", response_model=KnowledgeResponse)
def knowledge(
    q: str | None = Query(None, max_length=500, description="Optional search query"),
    harness: ReconHarness = Depends(get_harness),
) -> KnowledgeResponse:
    kb = harness.kb
    docs = [
        KnowledgeDocument(
            id=d.id, title=d.title, category=d.category, kind=d.kind, summary=d.summary,
            last_updated=d.last_updated, path=d.path, body=d.body,
            chunks=sum(1 for c in kb.chunks if c.doc_id == d.id),
        )
        for d in kb.documents.values()
    ]
    results = []
    if q and q.strip():
        results = [
            KnowledgeHit(doc_id=r.chunk.doc_id, title=r.chunk.doc_title, section=r.chunk.heading,
                         excerpt=r.chunk.text, score=r.score)
            for r in harness.company_context(q, k=6)
        ]
    return KnowledgeResponse(documents=docs, query=q, results=results)
