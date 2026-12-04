"""FastAPI application: HTTP interface for the Recon dashboard."""

import logging

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import audit, chat, policies
from app.api.schemas import HealthResponse
from app.core.config import get_settings
from app.harness.orchestrator import ReconHarness
from app.llm.provider import is_mock
from app.services.container import get_harness

VERSION = "0.1.0"
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Recon API", version=VERSION, description="Northwind AI governance harness")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _error(status: int, code: str, message: str, details: object = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details}})


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
    code = {404: "not_found", 400: "bad_request"}.get(exc.status_code, "http_error")
    return _error(exc.status_code, code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return _error(422, "validation_error", "Request validation failed", details)


@app.exception_handler(Exception)
async def unhandled_error(_: Request, exc: Exception) -> JSONResponse:
    logging.getLogger("recon.api").exception("unhandled error")
    return _error(500, "internal_error", "Recon encountered an internal error")


api = APIRouter(prefix="/api")


@api.get("/health", response_model=HealthResponse, tags=["system"])
def health(harness: ReconHarness = Depends(get_harness)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=VERSION,
        llm_provider=harness.provider.name,
        model=harness.provider.model,
        mock_mode=is_mock(harness.provider),
        knowledge_documents=len(harness.kb.documents),
        knowledge_chunks=len(harness.kb.chunks),
        guardrail_rules=harness.guardrails.rule_count,
    )


api.include_router(chat.router)
api.include_router(audit.router)
api.include_router(policies.router)
app.include_router(api)
