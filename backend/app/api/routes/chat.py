from fastapi import APIRouter, Depends

from app.api.schemas import ChatRequest
from app.harness.decision import Evaluation, ReconResult
from app.harness.orchestrator import ReconHarness
from app.services.container import get_harness

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ReconResult)
def chat(body: ChatRequest, harness: ReconHarness = Depends(get_harness)) -> ReconResult:
    """Run a request through the full Recon harness and generate a response."""
    return harness.ask(body.message, user_name=body.user_name, context=body.context, channel="api")


@router.post("/evaluate", response_model=Evaluation)
def evaluate(body: ChatRequest, harness: ReconHarness = Depends(get_harness)) -> Evaluation:
    """Evaluate a request against Northwind policies without generating a response."""
    return harness.check_policy(body.message, user_name=body.user_name, context=body.context, channel="api")
