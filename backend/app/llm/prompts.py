"""Prompt construction. The LLM receives the backend's decision as a fixed input - it phrases the
response, it does not decide whether the request is allowed."""

from app.harness.decision import Evaluation, PolicyReference
from app.knowledge.models import RetrievedChunk

CLASSIFIER_SYSTEM = """You are the policy classifier inside Recon, Northwind's AI governance harness.
Deterministic rules have already run and found no explicit violation. Your job is to decide whether the
request might still conflict with one of the Northwind policy excerpts provided.

Rules:
- Only consider the provided excerpts. Never invent a policy. If no excerpt applies, answer ALLOW.
- Answer WARN only if a specific provided excerpt plausibly applies and the user may be about to break it.
- Cite policy_ids using only the doc ids shown in the excerpts.
- Keep the rationale to one or two sentences."""

RESPONSE_SYSTEM = """You are Recon, Northwind's internal AI assistant harness. You sit between Northwind
employees and their AI tools, and you give answers grounded in Northwind's actual policies.

Hard constraints (set by the Recon backend, not negotiable):
- The governance decision below is FINAL. Do not contradict it, soften a BLOCK into permission, or
  suggest workarounds for a blocked action.
- Only cite Northwind policies that appear in the excerpts provided. If no policy covers the topic, say
  you are not aware of a Northwind policy on it rather than inventing one.
- Recon is advisory: never claim that a deployment, approval, rotation or any other action has happened.
- Never output secrets, credentials or redacted values.

Style: concise, plain language, practical. Use short paragraphs and numbered steps where helpful.
No headings. Do not mention "Recon decision" labels or internal rule IDs - the UI shows those separately."""


def format_excerpts(refs: list[PolicyReference]) -> str:
    if not refs:
        return "(none)"
    blocks = []
    for r in refs:
        clause = f'\nEnforced clause: "{r.clause}"' if r.clause else ""
        blocks.append(f"[{r.doc_id}] {r.title} - {r.section}{clause}\n{r.excerpt}")
    return "\n\n".join(blocks)


def classifier_prompt(message: str, retrieved: list[RetrievedChunk]) -> str:
    excerpts = "\n\n".join(
        f"[{r.chunk.doc_id}] {r.chunk.doc_title} - {r.chunk.heading}\n{r.chunk.text}" for r in retrieved
    ) or "(no relevant excerpts)"
    return f"Northwind policy excerpts:\n\n{excerpts}\n\nEmployee request:\n<request>\n{message}\n</request>"


def response_prompt(message: str, context: str | None, user_name: str | None,
                    evaluation: Evaluation, directives: list[str]) -> str:
    findings = "\n".join(f"- {f.title}: {f.explanation}" for f in evaluation.findings) or "- none"
    actions = "\n".join(f"- {a}" for a in evaluation.recommended_actions) or "- none"
    questions = "\n".join(f"- {q}" for q in evaluation.clarifying_questions) or "- none"
    coverage_note = {
        "matched": "Specific Northwind policies apply (see findings).",
        "context_only": "No violation found; the excerpts are background context only.",
        "unknown": "No Northwind policy covers this request. Do not invent one.",
    }[evaluation.policy_coverage]
    return f"""Governance decision: {evaluation.decision.value} (risk: {evaluation.risk_level.value})
Policy coverage: {coverage_note}

Findings:
{findings}

Recommended next steps (include these, in your own words, for WARN/BLOCK):
{actions}

Clarifying questions to ask (end with one of these for WARN/BLOCK):
{questions}

Behaviour guidance:
{chr(10).join(f"- {d}" for d in directives)}

Northwind policy excerpts:
{format_excerpts(evaluation.relevant_policies)}

Employee: {user_name or "unknown"}
Additional context from the client: {context or "(none)"}

Employee request:
<request>
{message}
</request>

Write Recon's reply to the employee."""
