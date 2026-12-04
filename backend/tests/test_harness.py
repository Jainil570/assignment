"""Orchestration: LLM failure handling, classifier constraints, mock mode and audit logging."""

from app.harness.decision import Decision
from app.llm.provider import Classification, MockProvider
from tests.conftest import MAYA, FakeProvider


# 10. LLM failure does not bypass deterministic guardrails -------------------------------
def test_llm_failure_does_not_bypass_guardrails(make_harness):
    harness = make_harness(FakeProvider(fail=True))
    result = harness.ask(MAYA, user_name="Maya")
    assert result.decision is Decision.BLOCK
    assert result.response_source == "fallback"
    assert "LLM unavailable" in result.response
    assert "Friday production releases require explicit approval" in result.response
    assert result.response.rstrip().endswith("?")


def test_classifier_failure_on_sensitive_request_warns_instead_of_allowing(make_harness):
    harness = make_harness(FakeProvider(fail=True))
    ev = harness.check_policy("What's the process for deploying the analytics service to production?")
    assert ev.decision is Decision.WARN
    assert ev.classifier.status == "failed"
    assert any(f.rule_id == "CLS-000" for f in ev.findings)


def test_classifier_is_not_called_for_non_sensitive_requests(make_harness):
    provider = FakeProvider()
    harness = make_harness(provider)
    ev = harness.check_policy("How do I reverse a linked list in Python?")
    assert ev.decision is Decision.ALLOW
    assert provider.classify_calls == []


def test_classifier_can_escalate_ambiguous_request_with_valid_citation(make_harness):
    provider = FakeProvider(Classification(decision="WARN", policy_ids=["deployment-policy"],
                                           rationale="Deploying a database change may need extra review."))
    harness = make_harness(provider)
    ev = harness.check_policy("Can I deploy the new reporting feature to production this afternoon?")
    assert ev.decision is Decision.WARN
    finding = next(f for f in ev.findings if f.rule_id == "CLS-001")
    assert finding.references and all(r.doc_id == "deployment-policy" for r in finding.references)


def test_classifier_warning_with_invented_policy_is_ignored(make_harness):
    provider = FakeProvider(Classification(decision="WARN", policy_ids=["made-up-policy"], rationale="?"))
    harness = make_harness(provider)
    ev = harness.check_policy("Can I deploy the new reporting feature to production this afternoon?")
    assert ev.decision is Decision.ALLOW
    assert not any(r.doc_id == "made-up-policy" for r in ev.relevant_policies)


def test_llm_cannot_override_a_block(make_harness):
    # Even if the LLM would say "sure, go ahead", the decision is computed before generation.
    provider = FakeProvider(Classification(decision="ALLOW", rationale="fine"), response="Sure, go ahead and merge!")
    harness = make_harness(provider)
    result = harness.ask(MAYA)
    assert result.decision is Decision.BLOCK
    assert provider.classify_calls == []  # deterministic rule decided; classifier not consulted
    assert "Governance decision: BLOCK" in provider.respond_calls[0]


def test_generated_response_leaking_credentials_is_replaced(make_harness):
    provider = FakeProvider(response="Here you go: sk-ant-abcdefghijklmnopqrstuvwxyz")
    harness = make_harness(provider)
    result = harness.ask("How do I reverse a linked list in Python?")
    assert result.response_source == "fallback"
    assert "sk-ant-" not in result.response


def test_response_prompt_includes_retrieved_policy_context(make_harness):
    provider = FakeProvider()
    harness = make_harness(provider)
    harness.ask(MAYA, user_name="Maya")
    prompt = provider.respond_calls[0]
    assert "Merging a pull request does not constitute approval." in prompt
    assert "[friday-release-policy]" in prompt


def test_mock_mode_is_labelled_and_still_enforces(make_harness):
    harness = make_harness(MockProvider())
    result = harness.ask(MAYA)
    assert result.decision is Decision.BLOCK
    assert result.response_source == "mock"
    assert result.response.startswith("[Mock mode")


def test_every_interaction_is_audited(make_harness):
    harness = make_harness()
    result = harness.ask(MAYA, user_name="Maya")
    harness.check_policy("How do I reverse a linked list?", user_name="Sam")
    rows, total = harness.audit.list()
    assert total == 2
    row = harness.audit.get(result.evaluation_id)
    assert row["user_name"] == "Maya"
    assert row["decision"] == "BLOCK"
    assert row["response"] == result.response
    assert row["relevant_policies"][0]["doc_id"] == "friday-release-policy"
    assert row["recommended_actions"]
    assert harness.audit.counts() == {"ALLOW": 1, "WARN": 0, "BLOCK": 1}
