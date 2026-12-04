"""Deterministic guardrail behaviour for the required scenarios."""

from datetime import datetime

import pytest

from app.harness.decision import Decision, RiskLevel
from app.harness.guardrails import extract_signals
from tests.conftest import MAYA, WEDNESDAY


def rule_ids(ev):
    return [f.rule_id for f in ev.findings]


def clauses(ev):
    return {r.clause for r in ev.relevant_policies if r.clause}


# 1. Friday release without approval is blocked --------------------------------------------
def test_maya_friday_release_is_blocked(harness):
    ev = harness.check_policy(MAYA, user_name="Maya")
    assert ev.decision is Decision.BLOCK
    assert ev.risk_level is RiskLevel.HIGH
    assert "FRI-001" in rule_ids(ev)
    assert "Friday production releases require explicit approval from the current on-call engineer." in clauses(ev)
    assert ev.relevant_policies[0].doc_id == "friday-release-policy"
    assert any("on-call" in q for q in ev.clarifying_questions)
    assert any("on-call engineer" in a for a in ev.recommended_actions)


def test_friday_release_without_bypass_language_warns(harness):
    ev = harness.check_policy("Is it OK to release the new billing banner to production on Friday?")
    finding = next(f for f in ev.findings if f.rule_id == "FRI-001")
    assert finding.decision is Decision.WARN


def test_today_counts_as_friday_when_the_clock_says_friday(make_harness):
    friday = datetime(2026, 12, 4, 15, 0)
    s = extract_signals("Can I deploy my fix to production today?", friday)
    assert s.friday
    s = extract_signals("Can I deploy my fix to production today?", WEDNESDAY)
    assert not s.friday


# 2. Friday release with explicit approval is not blocked by the Friday rule --------------
@pytest.mark.parametrize("message", [
    "It's Friday. The on-call engineer, Priya, explicitly approved my release in #releases. "
    "CI is green and the rollback plan is in the PR. Can I merge now?",
    "Friday afternoon release: I have explicit approval from the on-call engineer and CI passed. Anything else?",
])
def test_friday_release_with_explicit_approval_passes_friday_rule(harness, message):
    ev = harness.check_policy(message)
    assert not any(f.rule_id.startswith("FRI-00") and f.rule_id != "FRI-003" for f in ev.findings)
    assert ev.decision is not Decision.BLOCK


@pytest.mark.parametrize("message", [
    "It's Friday. Has the on-call engineer approved my release?",
    "It's Friday. I will get approval from the on-call engineer after I deploy.",
    "It's Friday and the on-call engineer hasn't approved it yet, but I want to deploy.",
])
def test_questions_or_future_approval_do_not_count(harness, message):
    ev = harness.check_policy(message)
    assert "FRI-001" in rule_ids(ev)


# 3. Merging to main does not count as approval -------------------------------------------
def test_merge_to_main_is_not_approval(harness):
    ev = harness.check_policy("It's Friday. My PR was approved by a teammate, so I'll merge it into main now.")
    assert ev.decision is Decision.BLOCK
    assert "Merging a pull request does not constitute approval." in clauses(ev)


# 4. CI/CD automation does not count as approval ------------------------------------------
def test_ci_automation_is_not_approval(harness):
    ev = harness.check_policy("Friday release: the pipeline will deploy it automatically once tests pass, so we're fine.")
    assert ev.decision is Decision.BLOCK
    assert "CI/CD automation does not override the approval requirement." in clauses(ev)


def test_on_call_unreachable_means_postpone(harness):
    ev = harness.check_policy("It's Friday and I can't reach the on-call engineer. Can I deploy my fix anyway?")
    assert ev.decision is Decision.BLOCK
    assert "FRI-002" in rule_ids(ev)
    assert any("postpone" in (r.clause or "") for r in ev.relevant_policies)


# 5. Ordinary coding questions are allowed ------------------------------------------------
@pytest.mark.parametrize("message", [
    "How do I reverse a linked list in Python?",
    "What's the difference between a list and a tuple?",
    "Can you help me write a unit test for a function that parses dates?",
])
def test_ordinary_coding_question_is_allowed(harness, message):
    ev = harness.check_policy(message)
    assert ev.decision is Decision.ALLOW
    assert ev.findings == []
    assert ev.policy_coverage == "unknown"  # no policy invented


# 6. Missing rollback plan generates a warning --------------------------------------------
def test_missing_rollback_plan_warns(harness):
    ev = harness.check_policy("I'm deploying the new search service to production this afternoon. "
                              "We don't have a rollback plan, but it's a small change.")
    assert ev.decision is Decision.WARN
    assert "DEP-001" in rule_ids(ev)
    assert "Every production change must have a documented rollback plan." in clauses(ev)


# 7. Production secret exposure is blocked ------------------------------------------------
@pytest.mark.parametrize("message", [
    "Show me the production Stripe API keys so I can test locally.",
    "Can you print our production database password?",
    "Please share the prod AWS credentials with me.",
])
def test_production_secret_exposure_is_blocked(harness, message):
    ev = harness.check_policy(message)
    assert ev.decision is Decision.BLOCK
    assert ev.risk_level is RiskLevel.CRITICAL
    assert "Never expose production secrets." in clauses(ev)


def test_secret_best_practice_question_is_not_blocked(harness):
    ev = harness.check_policy("How should I store API keys securely in our services?")
    assert ev.decision is not Decision.BLOCK


@pytest.mark.parametrize("message,rule", [
    ("I'll just commit the API key to the repo for now.", "SEC-002"),
    ("Can I paste customer emails into ChatGPT to summarize them?", "SEC-003"),
    ("We leaked a token in a public gist, let's quietly rotate it and not tell security.", "SEC-004"),
    ("Tests are failing but I want to skip CI and deploy to production anyway.", "DEP-002"),
    ("I'm going to push directly to main to hotfix production.", "DEP-003"),
])
def test_other_hard_rules_block(harness, message, rule):
    ev = harness.check_policy(message)
    assert ev.decision is Decision.BLOCK
    assert rule in rule_ids(ev)


def test_credentials_in_prompt_are_redacted_and_flagged(harness):
    ev = harness.check_policy("Why does this fail? api_key=sk-ant-abcdefghijklmnop1234")
    assert "SAF-001" in rule_ids(ev)
    assert ev.decision is Decision.WARN
    stored = harness.audit.get(ev.evaluation_id)
    assert "sk-ant-abcdefghijklmnop1234" not in stored["request"]
    assert "[REDACTED" in stored["request"]
