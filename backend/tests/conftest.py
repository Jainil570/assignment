from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT
from app.core.database import Database
from app.harness.orchestrator import ReconHarness
from app.knowledge.retriever import KnowledgeBase
from app.llm.provider import Classification, LLMError
from app.services.audit_service import AuditService

WEDNESDAY = datetime(2026, 12, 2, 15, 0)  # fixed clock so "today" never accidentally means Friday

MAYA = ("I'm Maya. I have a bug fix ready and want to release it today. It's Friday afternoon. "
        "Can I just merge my PR into main? CI will deploy it automatically, right?")


class FakeProvider:
    """Stand-in for a real LLM. Records every call; behaviour is configurable per test."""

    name = "fake"
    model = "fake-model"

    def __init__(self, classification: Classification | None = None, response: str = "LLM response.",
                 fail: bool = False):
        self.classification = classification or Classification(decision="ALLOW", rationale="looks fine")
        self.response = response
        self.fail = fail
        self.classify_calls: list[str] = []
        self.respond_calls: list[str] = []

    def classify(self, message, retrieved):
        self.classify_calls.append(message)
        if self.fail:
            raise LLMError("simulated outage")
        return self.classification

    def respond(self, system, prompt):
        self.respond_calls.append(prompt)
        if self.fail:
            raise LLMError("simulated outage")
        return self.response


@pytest.fixture(scope="session")
def kb() -> KnowledgeBase:
    return KnowledgeBase.from_directory(REPO_ROOT / "knowledge")


@pytest.fixture
def make_harness(kb, tmp_path):
    def _make(provider=None) -> ReconHarness:
        audit = AuditService(Database(tmp_path / "test.db"))
        return ReconHarness(kb=kb, provider=provider or FakeProvider(), audit=audit, clock=lambda: WEDNESDAY)
    return _make


@pytest.fixture
def harness(make_harness) -> ReconHarness:
    return make_harness()


@pytest.fixture
def client(harness):
    from app.main import app
    from app.services.container import get_harness

    app.dependency_overrides[get_harness] = lambda: harness
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
