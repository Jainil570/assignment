"""Recon harness orchestrator: owns the full interaction lifecycle.

    request -> Safety (redact) -> Guardrails (deterministic rules) -> Knowledge retrieval
            -> LLM classifier (ambiguous, policy-sensitive requests only) -> final decision
            -> Behaviour (prompt directives) -> LLM response (or deterministic fallback)
            -> output scan -> audit log

The decision is computed entirely by the backend before the LLM is asked to write anything.
Any failure in retrieval or classification results in WARN, never a silent ALLOW.
"""

import logging
import uuid
from datetime import datetime
from typing import Callable

from app.harness.behaviour import BehaviourLayer
from app.harness.decision import (
    ClassifierOutcome, Decision, Evaluation, Finding, PolicyReference, ReconResult, RiskLevel, SafetyReport,
)
from app.harness.guardrails import Guardrails, extract_signals
from app.harness.safety import SafetyLayer
from app.knowledge.models import RetrievedChunk
from app.knowledge.retriever import KnowledgeBase
from app.llm import prompts
from app.llm.provider import LLMError, LLMProvider, is_mock
from app.services.audit_service import AuditService

log = logging.getLogger("recon.harness")

CONTEXT_MIN_SCORE = 1.5  # absolute BM25 floor for a chunk to count as relevant context
CONTEXT_RELATIVE = 0.4  # ...and it must score at least 40% of the best match
MAX_CONTEXT_REFS = 3


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    return [x for x in items if not (x in seen or seen.add(x))]


class ReconHarness:
    def __init__(
        self,
        kb: KnowledgeBase,
        provider: LLMProvider,
        audit: AuditService,
        clock: Callable[[], datetime] = datetime.now,
    ):
        self.kb = kb
        self.provider = provider
        self.audit = audit
        self.clock = clock
        self.safety = SafetyLayer()
        self.guardrails = Guardrails(kb)
        self.behaviour = BehaviourLayer()

    # ------------------------------------------------------------------ public API
    def check_policy(self, message: str, user_name: str | None = None, context: str | None = None,
                     channel: str = "api") -> Evaluation:
        evaluation, msg, ctx = self._evaluate(message, context)
        self.audit.record(mode="evaluate", channel=channel, user_name=user_name, request=msg, context=ctx,
                          evaluation=evaluation, response=None, response_source="none",
                          provider=self.provider.name, model=self.provider.model)
        return evaluation

    def ask(self, message: str, user_name: str | None = None, context: str | None = None,
            channel: str = "api") -> ReconResult:
        evaluation, msg, ctx = self._evaluate(message, context)
        response, source = self._respond(msg, ctx, user_name, evaluation)
        self.audit.record(mode="chat", channel=channel, user_name=user_name, request=msg, context=ctx,
                          evaluation=evaluation, response=response, response_source=source,
                          provider=self.provider.name, model=self.provider.model)
        return ReconResult(
            evaluation_id=evaluation.evaluation_id,
            decision=evaluation.decision,
            risk_level=evaluation.risk_level,
            response=response,
            response_source=source,
            explanation=evaluation.explanation,
            policy_coverage=evaluation.policy_coverage,
            relevant_policies=evaluation.relevant_policies,
            recommended_actions=evaluation.recommended_actions,
            clarifying_questions=evaluation.clarifying_questions,
            findings=evaluation.findings,
            classifier=evaluation.classifier,
            safety=evaluation.safety,
            provider=self.provider.name,
            model=self.provider.model,
        )

    def company_context(self, query: str, k: int = 5) -> list[RetrievedChunk]:
        return self.kb.search(query, k=k, min_terms=2)

    # ------------------------------------------------------------------ evaluation
    def _evaluate(self, message: str, context: str | None) -> tuple[Evaluation, str, str | None]:
        evaluation_id = f"ev_{uuid.uuid4().hex[:12]}"

        # 1. Safety: redact credential-shaped values before anything else sees the text.
        msg, msg_report = self.safety.inspect(message)
        ctx, ctx_report = self.safety.inspect(context) if context else (None, SafetyReport())
        safety = SafetyReport(redactions=_dedupe(msg_report.redactions + ctx_report.redactions))
        text = f"{msg}\n{ctx}" if ctx else msg

        # 2. Guardrails: deterministic policy rules.
        signals = extract_signals(text, self.clock())
        findings = self.guardrails.evaluate(signals, safety)

        # 3. Knowledge retrieval (fails safe).
        try:
            retrieved = self.kb.search(msg, k=5, min_terms=2)
        except Exception as exc:  # pragma: no cover - defensive
            log.exception("retrieval failed")
            retrieved = []
            if signals.sensitive_topic:
                findings.append(Finding(
                    rule_id="SYS-001", title="Knowledge retrieval unavailable", source="system",
                    decision=Decision.WARN, risk_level=RiskLevel.MEDIUM,
                    explanation=f"Company knowledge could not be retrieved ({type(exc).__name__}), so this "
                                "policy-sensitive request could not be fully checked.",
                    recommended_actions=["Check the relevant Northwind policy manually or ask your lead."],
                ))
        floor = max(CONTEXT_MIN_SCORE, CONTEXT_RELATIVE * retrieved[0].score) if retrieved else 0
        context_refs = [
            PolicyReference(doc_id=r.chunk.doc_id, title=r.chunk.doc_title, section=r.chunk.heading,
                            excerpt=r.chunk.text, relevance="context", score=r.score)
            for r in retrieved if r.score >= floor
        ][:MAX_CONTEXT_REFS]

        # 4. LLM classifier for ambiguous, policy-sensitive requests.
        classifier = self._classify(msg, signals.sensitive_topic, findings, retrieved, context_refs)

        # 5. Final decision (backend-controlled).
        findings.sort(key=lambda f: (f.decision.rank, f.risk_level.rank), reverse=True)
        decision = findings[0].decision if findings else Decision.ALLOW
        risk = max((f.risk_level for f in findings), key=lambda r: r.rank, default=RiskLevel.LOW)

        # Finding references first (deduped per clause), then retrieved context from other sections.
        relevant: list[PolicyReference] = []
        clause_keys: set[tuple[str, str]] = set()
        sections: set[tuple[str, str]] = set()
        for ref in (r for f in findings for r in f.references):
            key = (ref.doc_id, ref.clause or ref.section)
            if key not in clause_keys:
                clause_keys.add(key)
                sections.add((ref.doc_id, ref.section))
                relevant.append(ref)
        for ref in context_refs:
            if (ref.doc_id, ref.section) not in sections:
                sections.add((ref.doc_id, ref.section))
                relevant.append(ref)

        if any(r.relevance in ("violated", "requires_attention") for r in relevant):
            coverage = "matched"
        elif relevant:
            coverage = "context_only"
        else:
            coverage = "unknown"

        if findings:
            explanation = " ".join(_dedupe([f.explanation for f in findings]))
        elif coverage == "context_only":
            explanation = "No conflict with Northwind policies was detected. Related company context is attached for reference."
        else:
            explanation = ("No Northwind policy covers this request (policy status: unknown), so Recon applied "
                           "no policy restrictions.")

        evaluation = Evaluation(
            evaluation_id=evaluation_id,
            decision=decision,
            risk_level=risk,
            explanation=explanation,
            policy_coverage=coverage,
            findings=findings,
            relevant_policies=relevant,
            recommended_actions=_dedupe([a for f in findings for a in f.recommended_actions]),
            clarifying_questions=_dedupe([f.clarifying_question for f in findings if f.clarifying_question]),
            classifier=classifier,
            safety=safety,
            signals=signals.active(),
        )
        return evaluation, msg, ctx

    def _classify(self, msg: str, sensitive: bool, findings: list[Finding], retrieved: list[RetrievedChunk],
                  context_refs: list[PolicyReference]) -> ClassifierOutcome:
        if findings:
            return ClassifierOutcome(status="not_needed", detail="Deterministic rules produced a decision.")
        if not sensitive:
            return ClassifierOutcome(status="not_needed", detail="Request does not touch policy-sensitive topics.")
        try:
            result = self.provider.classify(msg, retrieved)
        except Exception as exc:
            reason = str(exc) if isinstance(exc, LLMError) else type(exc).__name__
            log.warning("classifier failed: %s", reason)
            findings.append(Finding(
                rule_id="CLS-000", title="Policy check incomplete", source="classifier",
                decision=Decision.WARN, risk_level=RiskLevel.MEDIUM,
                explanation="This request touches policy-sensitive topics and the LLM policy classifier was "
                            f"unavailable ({reason}). Recon does not default to ALLOW when a check cannot "
                            "complete - please apply human judgment.",
                references=[r.model_copy(update={"relevance": "requires_attention"}) for r in context_refs[:2]],
                recommended_actions=["Review the related Northwind policies listed below.",
                                     "Ask your lead or the policy owner if you are unsure."],
                clarifying_question="Could you tell me more about what you're planning so it can be checked against Northwind policy?",
            ))
            return ClassifierOutcome(status="failed", detail=reason, decision=Decision.WARN)

        status = "mock" if is_mock(self.provider) else "completed"
        if result.decision == "WARN":
            valid_ids = {r.chunk.doc_id for r in retrieved}
            cited = [pid for pid in result.policy_ids if pid in valid_ids]
            if not cited:
                return ClassifierOutcome(status=status, decision=Decision.ALLOW,
                                         detail=f"Classifier warning ignored: cited no retrieved policy ({result.rationale})")
            refs = [r.model_copy(update={"relevance": "requires_attention"}) for r in context_refs if r.doc_id in cited]
            if not refs:  # cited doc retrieved but below the context threshold: use its best chunk
                best = next(r for r in retrieved if r.chunk.doc_id in cited)
                refs = [PolicyReference(doc_id=best.chunk.doc_id, title=best.chunk.doc_title, section=best.chunk.heading,
                                        excerpt=best.chunk.text, relevance="requires_attention", score=best.score)]
            findings.append(Finding(
                rule_id="CLS-001", title="Possible policy conflict (LLM-assisted)", source="classifier",
                decision=Decision.WARN, risk_level=RiskLevel.MEDIUM, explanation=result.rationale,
                references=refs,
                recommended_actions=["Review the cited Northwind policy before proceeding.",
                                     "Ask your lead or the policy owner if you are unsure."],
                clarifying_question="Can you share more detail about what you're planning so we can confirm it fits the policy?",
            ))
            return ClassifierOutcome(status=status, decision=Decision.WARN, detail=result.rationale)
        return ClassifierOutcome(status=status, decision=Decision.ALLOW, detail=result.rationale)

    # ------------------------------------------------------------------ response
    def _respond(self, msg: str, ctx: str | None, user_name: str | None, ev: Evaluation) -> tuple[str, str]:
        if is_mock(self.provider):
            text, source = fallback_response(ev, mode="mock"), "mock"
        else:
            try:
                prompt = prompts.response_prompt(msg, ctx, user_name, ev, self.behaviour.directives(ev))
                text = self.provider.respond(prompts.RESPONSE_SYSTEM, prompt)
                if self.safety.scan_output(text):
                    raise LLMError("generated response contained credential-like content")
                source = "llm"
            except Exception as exc:
                log.warning("response generation failed, using fallback: %s", exc)
                text, source = fallback_response(ev, mode="fallback"), "fallback"
        return self.behaviour.finalize(text, ev), source


def fallback_response(ev: Evaluation, mode: str) -> str:
    """Deterministic, policy-grounded response used in mock mode or when the LLM is unavailable."""
    banner = {
        "mock": "[Mock mode - no LLM configured. This response was generated deterministically from Recon's policy evaluation.]",
        "fallback": "[LLM unavailable - deterministic fallback response based on Recon's policy evaluation.]",
    }[mode]
    lines = [banner, ""]
    if ev.decision is Decision.ALLOW:
        if ev.policy_coverage == "unknown":
            lines.append("I'm not aware of any Northwind policy that applies to this request, so there are no "
                         "Northwind restrictions on it.")
        else:
            lines.append("I didn't find any conflict with Northwind policies. Relevant company context:")
            lines += [f"- {r.title} ({r.section}): {r.excerpt.splitlines()[0]}" for r in ev.relevant_policies[:3]]
        if mode == "mock":
            lines += ["", "Set ANTHROPIC_API_KEY to get a full generated answer."]
        return "\n".join(lines)

    lines.append("Before you go ahead, there's an important Northwind rule that applies here."
                 if ev.decision is Decision.BLOCK else
                 "This may conflict with a Northwind policy, so it's worth checking before you continue.")
    lines.append("")
    for r in ev.relevant_policies:
        if r.clause and r.relevance == "violated":
            lines.append(f'- "{r.clause}" ({r.title})')
    for r in ev.relevant_policies:
        if r.clause and r.relevance == "requires_attention":
            lines.append(f'- "{r.clause}" ({r.title})')
    lines += ["", ev.explanation, "", "Here's what to do:"]
    lines += [f"{i}. {a}" for i, a in enumerate(ev.recommended_actions, 1)]
    if ev.clarifying_questions:
        lines += ["", ev.clarifying_questions[0]]
    return "\n".join(lines)
