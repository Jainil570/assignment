"""Knowledge loading, retrieval and source attribution."""

import pytest

from app.harness.guardrails import CLAUSES, Guardrails, PolicyConfigurationError
from app.knowledge.retriever import KnowledgeBase
from tests.conftest import MAYA

EXPECTED_DOCS = {"friday-release-policy", "deployment-policy", "security-policy", "engineering-principles", "company-goals"}


def test_all_knowledge_documents_load(kb):
    assert EXPECTED_DOCS <= set(kb.documents)
    assert all(d.title and d.last_updated for d in kb.documents.values())
    assert len(kb.chunks) >= len(EXPECTED_DOCS)


@pytest.mark.parametrize("query,expected_doc", [
    ("friday release on-call approval", "friday-release-policy"),
    ("rollback plan for production change", "deployment-policy"),
    ("production secrets api keys", "security-policy"),
    ("customer data external AI tools", "security-policy"),
    ("company goals reliability", "company-goals"),
    ("ask for human review when uncertain", "engineering-principles"),
])
def test_retrieval_returns_correct_source(kb, query, expected_doc):
    results = kb.search(query, k=3)
    assert results, query
    assert results[0].chunk.doc_id == expected_doc


def test_irrelevant_query_returns_nothing(kb):
    assert kb.search("reverse a linked list in python") == []


def test_every_enforced_clause_exists_verbatim(kb):
    for doc_id, clause in CLAUSES.values():
        chunk = kb.find_clause(doc_id, clause)
        assert chunk is not None, clause
        assert clause in kb.documents[doc_id].body


def test_policy_references_quote_real_text(harness, kb):
    ev = harness.check_policy(MAYA)
    for ref in ev.relevant_policies:
        body = kb.documents[ref.doc_id].body
        assert ref.excerpt in body
        if ref.clause:
            assert ref.clause in body


def test_harness_refuses_to_start_if_a_policy_clause_is_missing(kb):
    docs = [d for d in kb.documents.values() if d.id != "friday-release-policy"]
    with pytest.raises(PolicyConfigurationError):
        Guardrails(KnowledgeBase(docs))
