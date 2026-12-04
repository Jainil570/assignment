"""Builds the single shared harness used by both the HTTP API and the MCP server."""

from functools import lru_cache

from app.core.config import get_settings
from app.core.database import Database
from app.harness.orchestrator import ReconHarness
from app.knowledge.retriever import KnowledgeBase
from app.llm.provider import build_provider
from app.services.audit_service import AuditService


@lru_cache
def get_harness() -> ReconHarness:
    settings = get_settings()
    kb = KnowledgeBase.from_directory(settings.recon_knowledge_dir)
    audit = AuditService(Database(settings.recon_db_path))
    return ReconHarness(kb=kb, provider=build_provider(settings), audit=audit)
