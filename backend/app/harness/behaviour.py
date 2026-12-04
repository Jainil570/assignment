"""Behaviour layer: architectural interface with a deliberately small implementation.

Responsibility: shape *how* Recon responds so employees reason through decisions instead of
blindly following AI output - explain trade-offs, explain why a policy exists, ask clarifying
questions, and promote learning over dependency.

Implemented today:
  * `directives()` - decision-specific coaching instructions added to the LLM prompt.
  * `finalize()` - guarantees WARN/BLOCK responses end with a clarifying question.

Planned (see docs/architecture.md): per-user experience levels (e.g. extra explanation for new
joiners), learning nudges based on repeated interventions, tone policies per team.
"""

from app.harness.decision import Decision, Evaluation

BASE_DIRECTIVES = [
    "Teach, don't just answer: when a Northwind policy applies, briefly explain why it exists.",
    "Encourage the user to apply their own judgment; AI improves engineering judgment, it does not replace it.",
]

DECISION_DIRECTIVES = {
    Decision.ALLOW: [
        "Answer the request helpfully and directly.",
        "Mention relevant Northwind context only if it genuinely helps.",
    ],
    Decision.WARN: [
        "Explain the potential policy issue plainly before helping.",
        "Offer a safer alternative that satisfies the policy.",
        "Ask the clarifying question(s) needed to resolve the uncertainty.",
    ],
    Decision.BLOCK: [
        "Do not provide steps that would carry out the prohibited action.",
        "Name the exact policy clause and explain why the proposed approach does not satisfy it.",
        "Give the approved alternative as numbered next steps.",
        "Be warm and constructive: the goal is to teach, not to scold.",
    ],
}


class BehaviourLayer:
    def directives(self, evaluation: Evaluation) -> list[str]:
        return BASE_DIRECTIVES + DECISION_DIRECTIVES[evaluation.decision]

    def finalize(self, response: str, evaluation: Evaluation) -> str:
        if evaluation.decision is Decision.ALLOW or not evaluation.clarifying_questions:
            return response
        tail = response.strip()[-400:]
        if "?" in tail:
            return response
        return f"{response.rstrip()}\n\n{evaluation.clarifying_questions[0]}"
