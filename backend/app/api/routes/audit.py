from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.schemas import InteractionDetail, InteractionList, OverviewResponse, summarize
from app.harness.orchestrator import ReconHarness
from app.services.container import get_harness

router = APIRouter(tags=["audit"])


@router.get("/overview", response_model=OverviewResponse)
def overview(harness: ReconHarness = Depends(get_harness)) -> OverviewResponse:
    counts = harness.audit.counts()
    recent, _ = harness.audit.list(limit=10)
    return OverviewResponse(
        total=sum(counts.values()), allowed=counts["ALLOW"], warned=counts["WARN"], blocked=counts["BLOCK"],
        recent=[summarize(r) for r in recent],
    )


@router.get("/interactions", response_model=InteractionList)
def list_interactions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    decision: str | None = Query(None, pattern="^(ALLOW|WARN|BLOCK)$"),
    harness: ReconHarness = Depends(get_harness),
) -> InteractionList:
    rows, total = harness.audit.list(limit=limit, offset=offset, decision=decision)
    return InteractionList(items=[summarize(r) for r in rows], total=total)


@router.get("/interactions/{interaction_id}", response_model=InteractionDetail)
def get_interaction(interaction_id: str, harness: ReconHarness = Depends(get_harness)) -> InteractionDetail:
    row = harness.audit.get(interaction_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Interaction '{interaction_id}' not found")
    return InteractionDetail(**row)
