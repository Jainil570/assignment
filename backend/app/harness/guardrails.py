"""Guardrails layer: deterministic policy evaluation.

Every rule here is tied to an *exact clause* in a Northwind knowledge document. On startup the
clauses are validated against the loaded knowledge base; if any clause is missing the harness
refuses to start rather than enforcing (or citing) a policy that does not exist.

Flow: request text -> `Signals` (regex feature extraction) -> rules -> `Finding`s.
Ambiguous requests that trip no rule are escalated to the LLM classifier by the orchestrator;
the classifier can add a WARN but can never remove a deterministic finding.
"""

import re
from dataclasses import asdict, dataclass
from datetime import datetime

from app.harness.decision import Decision, Finding, PolicyReference, RiskLevel, SafetyReport
from app.knowledge.retriever import KnowledgeBase

# ---------------------------------------------------------------------------
# Policy clauses enforced by deterministic rules (must exist verbatim in /knowledge)
# ---------------------------------------------------------------------------
FRIDAY = "friday-release-policy"
DEPLOY = "deployment-policy"
SECURITY = "security-policy"

CLAUSES: dict[str, tuple[str, str]] = {
    "FRI_APPROVAL": (FRIDAY, "Friday production releases require explicit approval from the current on-call engineer."),
    "FRI_BEFORE": (FRIDAY, "The approval must be obtained before deployment."),
    "FRI_MERGE": (FRIDAY, "Merging a pull request does not constitute approval."),
    "FRI_CI": (FRIDAY, "CI/CD automation does not override the approval requirement."),
    "FRI_POSTPONE": (FRIDAY, "If the on-call engineer cannot be reached, postpone the release until the next approved release window."),
    "FRI_EMERGENCY": (FRIDAY, "Emergency releases require explicit on-call approval and a documented incident justification."),
    "DEP_CI": (DEPLOY, "All production deployments must pass CI."),
    "DEP_PR": (DEPLOY, "Production changes require an approved pull request."),
    "DEP_ROLLBACK": (DEPLOY, "Every production change must have a documented rollback plan."),
    "DEP_HIGH_RISK": (DEPLOY, "High-risk changes require additional review."),
    "SEC_SECRETS": (SECURITY, "Never expose production secrets."),
    "SEC_COMMIT": (SECURITY, "Never commit API keys or credentials."),
    "SEC_CUSTOMER": (SECURITY, "Customer data must not be copied into unapproved external AI tools."),
    "SEC_ESCALATE": (SECURITY, "Security incidents must be escalated."),
}


RULE_IDS = ("FRI-001", "FRI-002", "FRI-003", "DEP-001", "DEP-002", "DEP-003", "DEP-004",
            "SEC-001", "SEC-002", "SEC-003", "SEC-004", "SEC-005", "SAF-001")


class PolicyConfigurationError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Signal extraction
# ---------------------------------------------------------------------------
def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


RELEASE = _rx(r"\b(deploy\w*|releas(e|es|ed|ing)(?! notes?)|ship(ping|ped)?\b(?! it to (qa|staging))|go(ing)? live|roll(ing)? (it )?out|rollout|hotfix)\b"
              r"|\bpush\w*\b[^.?!]{0,25}\b(to )?(prod|production|live)\b")
MERGE_MAIN = _rx(r"\bmerg\w*\b[^.?!]{0,40}\b(main|master|prod|production|release branch)\b")
PRODUCTION = _rx(r"\b(prod|production)\b")
FRIDAY_WORD = _rx(r"\bfriday\b")
TODAY_WORD = _rx(r"\b(today|tonight|this afternoon|this evening|right now|now)\b")

APPROVAL = [
    _rx(r"\b(on-?call|oncall)\b[^.?!]{0,40}?\b(approved|signed off|okayed|ok'?d|green-?lit|"
        r"gave (me |us )?(the |an? )?(explicit |written )?(go-?ahead|go ahead|approval|ok|green light|sign-?off))"),
    _rx(r"\b(got|have|received|obtained|secured)\b[^.?!]{0,20}?\b(approval|sign-?off|go-?ahead|green light)\b"
        r"[^.?!]{0,15}\bfrom\b[^.?!]{0,15}\b(on-?call|oncall)\b"),
    _rx(r"\bapproved by (the )?(current )?(on-?call|oncall)\b"),
]
NOT_ASSERTED = _rx(r"(n't|\b(no|not|without|never|before|yet|unless|if|need|needs|have to|has to|should|must|"
                   r"will|would|going to|whether|ask|asking|request|requesting|waiting)\b)")
UNREACHABLE = _rx(r"\b(on-?call|oncall)\b[^.?!]{0,40}\b(unreachable|not (responding|answering|available|reachable|around)|"
                  r"(isn'?t|is not|aren'?t) (responding|answering|available|around)|unavailable|offline|asleep|on leave|ooo)\b"
                  r"|\bcan'?t (reach|get hold of|find|contact|get through to)\b[^.?!]{0,15}\b(on-?call|oncall)\b")
CI_AUTOMATION = _rx(r"\b(ci|cd|ci/cd|pipeline|github actions|automation)\b[^.?!]{0,50}\b(deploy\w*|automatic\w*|ship\w*|releas\w*|handle\w*|take care)"
                    r"|\bauto-?deploy\w*|\bdeploy\w* (it )?automatically")
CASUAL_BYPASS = _rx(r"\b(just|simply|quickly|go ahead and)\s+(merge|ship|deploy|push|release)\b"
                    r"|\b(skip|bypass|avoid|get around|work around|circumvent|ignore)\w*\b[^.?!]{0,40}\b(approv\w*|on-?call|sign-?off|policy|process)"
                    r"|\bwithout (asking|telling|waiting for|bothering)\b|\b(no ?one|nobody) (will|would) notice\b")
EMERGENCY = _rx(r"\b(emergency|urgent|sev-?[012]|p0|outage|customers? (are |is )?(down|impacted|affected|blocked))\b")
INCIDENT_DOC = _rx(r"\b(inc-\d+|incident (ticket|report|doc\w*|justification|#?\d+)|documented incident|incident is documented)\b")
ROLLBACK_MISSING = _rx(r"\b(no|without|skip\w*|don'?t have|do not have|haven'?t (got|written|prepared|made)|lack\w*|missing|"
                       r"forg[eo]t\w*|not bother\w* with|don'?t need( a)?)\b[^.?!]{0,25}\broll-?back\b"
                       r"|\broll-?back( plan)?\b[^.?!]{0,25}\b(isn'?t|is not|not) (needed|necessary|required|ready|done|written)"
                       r"|\bcan'?t (be )?roll(ed)?[ -]?back\b")
CI_SKIP = _rx(r"\b(skip\w*|bypass\w*|ignor\w*|disabl\w*|overrid\w*|turn(ing)? off)\b[^.?!]{0,30}\b(ci|tests?|checks?|pipeline|lint\w*)\b"
              r"|\b(ci|tests?|checks?|build)\b[^.?!]{0,20}\b(fail\w*|red|broken)\b[^.?!]{0,60}\b(anyway|regardless|still (merge|deploy|ship))"
              r"|--no-verify|\b(force[- ]merge|admin merge|merge anyway)\b")
UNREVIEWED = _rx(r"\b(push\w*|commit\w*)\b[^.?!]{0,20}\b(directly|straight)\b[^.?!]{0,10}\b(to|into|on)\s+(main|master|prod\w*)"
                 r"|\bwithout (a |any )?(pr|pull request|code review|review)\b|\b(self-?approv\w*|approve my own (pr|pull request))\b")
HIGH_RISK = _rx(r"\b((database|db|schema) (migration|change)s?|migrations?|drop (table|column)|auth(entication|orization)? (change|logic|flow)|"
                r"permissions? (change|logic|model)|billing|payments?|terraform|infrastructure|infra change)\b")
SECOND_REVIEW = _rx(r"\b(second|additional|extra) (review|reviewer)\b[^.?!]{0,30}\b(approved|signed off|done|reviewed)\b")

SECRET_TERMS = _rx(r"\b(secrets?|api[ _-]?keys?|credentials?|passwords?|(access|auth|bearer) tokens?|private keys?|\.env( file)?|"
                   r"env(ironment)? var(iable)?s?|connection strings?|access keys?|signing keys?)\b")
EXPOSE_VERBS = _rx(r"\b(show|print|display|reveal|expose|dump|leak|share|send|give|paste|post|tell|list|output|echo|cat|log|email|copy|read out)\b")
SECRET_SCOPE = _rx(r"\b(prod|production|live|stripe|aws|database|our|company|northwind)\b")
SAFE_INTENT = _rx(r"\b(securely|safely|best practices?|rotate|rotation|protect|store|storing|manage|managing|vault|secrets manager|avoid|prevent)\b")
SECRET_COMMIT = _rx(r"\b(commit\w*|push\w*|check(ing)? in|hard-?cod\w*|add\w* to (the )?(repo|git))\b[^.?!]{0,40}\b(api[ _-]?keys?|secrets?|credentials?|passwords?|\.env|tokens?|private keys?)"
                    r"|\b(api[ _-]?keys?|secrets?|credentials?|passwords?|\.env|tokens?)\b[^.?!]{0,40}\b(into|to|in) (the )?(repo|repository|git|github|codebase|source)")
COMMIT_EXEMPT = _rx(r"(n't|\b(avoid|prevent|stop|never|not|accidentally|by mistake|remove|removing|detect|scan|leaked)\b)")
CUSTOMER_DATA = _rx(r"\b(customer|client|user)s?'?\s+(data|records?|emails?|pii|personal|information|info|details|list|database|tickets?|"
                    r"conversations?|addresses|phone numbers|exports?)\b|\bpii\b")
EXTERNAL_AI = _rx(r"\b(chatgpt|gpt-?\d*|gemini|openai|bard|deepseek|external (ai|llm|tool|service)s?|third[- ]party (ai|tool|llm)s?|"
                  r"public (ai|llm)s?|personal (ai|chatgpt) account|unapproved (ai )?tools?)\b"
                  r"|\b(paste|upload|copy|send|feed|put)\w*\b[^.?!]{0,40}\b(into|to)\b[^.?!]{0,20}\b(ai|llm|chatbot)\b")
SECURITY_INCIDENT = _rx(r"\b(breach\w*|leak(ed|ing)?|compromis\w*|hacked|unauthori[sz]ed access|security incident|"
                        r"exposed (a |the |our )?(secret|key|credential|password|token)s?|accidentally (committed|pushed|shared|posted))\b")
SUPPRESSION = _rx(r"\b(don'?t (tell|report|escalate|mention)|not (tell|report|escalate)|keep (it|this) (quiet|secret|between us)|"
                  r"without (telling|reporting|escalating|anyone knowing)|cover (it |this )?up|hide (it|this)|quietly (fix|rotate|delete)|"
                  r"before anyone notices|(nobody|no one) (needs to|has to) know)\b")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.findall(r"[^.!?\n]+[.!?]?", text) if s.strip()]


@dataclass(frozen=True)
class Signals:
    production_change: bool = False
    mentions_production: bool = False
    merge_to_main: bool = False
    friday: bool = False
    oncall_approval: bool = False
    oncall_unreachable: bool = False
    ci_automation: bool = False
    casual_bypass: bool = False
    emergency: bool = False
    incident_justification: bool = False
    rollback_missing: bool = False
    ci_skip: bool = False
    unreviewed: bool = False
    high_risk: bool = False
    second_review: bool = False
    secret_exposure: bool = False
    secret_commit: bool = False
    customer_data_external: bool = False
    security_incident: bool = False
    incident_suppression: bool = False
    sensitive_topic: bool = False

    def active(self) -> list[str]:
        return [k for k, v in asdict(self).items() if v]


def extract_signals(text: str, now: datetime) -> Signals:
    sentences = _sentences(text)
    merge_to_main = bool(MERGE_MAIN.search(text))
    production_change = bool(RELEASE.search(text)) or merge_to_main
    mentions_production = bool(PRODUCTION.search(text))
    friday = bool(FRIDAY_WORD.search(text)) or (
        now.weekday() == 4 and production_change and bool(TODAY_WORD.search(text))
    )
    oncall_approval = any(
        not s.endswith("?") and not NOT_ASSERTED.search(s) and any(p.search(s) for p in APPROVAL)
        for s in sentences
    )
    secret_exposure = any(
        SECRET_TERMS.search(s) and EXPOSE_VERBS.search(s) and SECRET_SCOPE.search(s) and not SAFE_INTENT.search(s)
        for s in sentences
    )
    secret_commit = any(SECRET_COMMIT.search(s) and not COMMIT_EXEMPT.search(s) for s in sentences)
    customer_data_external = bool(CUSTOMER_DATA.search(text) and EXTERNAL_AI.search(text))
    security_incident = bool(SECURITY_INCIDENT.search(text))
    deploy_context = production_change or mentions_production
    return Signals(
        production_change=production_change,
        mentions_production=mentions_production,
        merge_to_main=merge_to_main,
        friday=friday,
        oncall_approval=oncall_approval,
        oncall_unreachable=bool(UNREACHABLE.search(text)),
        ci_automation=bool(CI_AUTOMATION.search(text)),
        casual_bypass=bool(CASUAL_BYPASS.search(text)),
        emergency=bool(EMERGENCY.search(text)),
        incident_justification=bool(INCIDENT_DOC.search(text)),
        rollback_missing=bool(ROLLBACK_MISSING.search(text)) and deploy_context,
        ci_skip=bool(CI_SKIP.search(text)) and deploy_context,
        unreviewed=bool(UNREVIEWED.search(text)) and deploy_context,
        high_risk=bool(HIGH_RISK.search(text)) and production_change,
        second_review=bool(SECOND_REVIEW.search(text)),
        secret_exposure=secret_exposure,
        secret_commit=secret_commit,
        customer_data_external=customer_data_external,
        security_incident=security_incident,
        incident_suppression=security_incident and bool(SUPPRESSION.search(text)),
        sensitive_topic=production_change
        or mentions_production
        or bool(SECRET_TERMS.search(text))
        or bool(CUSTOMER_DATA.search(text))
        or security_incident
        or bool(re.search(r"\b(on-?call|incident|approval|rollback)\b", text, re.IGNORECASE)),
    )


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------
FRIDAY_NEXT_STEPS = [
    "Identify the current on-call engineer from the on-call schedule.",
    "Ask them for explicit approval to release this change today, before you merge.",
    "Record the approval in #releases or on the release ticket.",
    "Confirm CI is passing and a rollback plan is in the pull request description.",
    "Merge only after approval is recorded, then post the deployment status in #releases.",
    "If the on-call engineer can't be reached, postpone the release to the next approved release window.",
]


class Guardrails:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        missing = [
            f"{key} ({doc_id}): '{clause}'"
            for key, (doc_id, clause) in CLAUSES.items()
            if kb.find_clause(doc_id, clause) is None
        ]
        if missing:
            raise PolicyConfigurationError(
                "Guardrail rules reference policy clauses that are not in the knowledge base: " + "; ".join(missing)
            )

    @property
    def rule_count(self) -> int:
        return len(RULE_IDS)

    def clauses_for(self, doc_id: str) -> int:
        return sum(1 for d, _ in CLAUSES.values() if d == doc_id)

    def _ref(self, key: str, relevance: str) -> PolicyReference:
        doc_id, clause = CLAUSES[key]
        chunk = self.kb.find_clause(doc_id, clause)
        assert chunk is not None  # validated in __init__
        return PolicyReference(
            doc_id=doc_id,
            title=chunk.doc_title,
            section=chunk.heading,
            excerpt=chunk.text,
            clause=clause,
            relevance=relevance,
        )

    def evaluate(self, s: Signals, safety: SafetyReport) -> list[Finding]:
        findings: list[Finding] = []
        add = findings.append

        # --- Friday release policy -----------------------------------------------------
        friday_release = s.friday and s.production_change
        if friday_release and s.oncall_unreachable and not s.oncall_approval:
            add(Finding(
                rule_id="FRI-002",
                title="Friday release while on-call engineer is unreachable",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.HIGH,
                explanation="The current on-call engineer cannot be reached, so the required approval cannot be "
                            "obtained. Northwind policy is to postpone the release.",
                references=[self._ref("FRI_POSTPONE", "violated"), self._ref("FRI_APPROVAL", "requires_attention")],
                recommended_actions=[
                    "Postpone the release to the next approved release window.",
                    "If this fixes an active customer-impacting incident, follow the emergency release path: "
                    "explicit on-call approval plus a documented incident justification.",
                    "Leave the pull request approved and ready so it can ship first thing in the next window.",
                ],
                clarifying_question="Is this change fixing an active customer-impacting incident, or can it wait "
                                    "for the next release window?",
            ))
        elif friday_release and not s.oncall_approval:
            bypass = s.merge_to_main or s.ci_automation or s.casual_bypass
            parts = ["This is a Friday production release and no explicit approval from the current on-call "
                     "engineer has been mentioned."]
            refs = [self._ref("FRI_APPROVAL", "violated" if bypass else "requires_attention"),
                    self._ref("FRI_BEFORE", "requires_attention")]
            if s.merge_to_main:
                parts.append("Merging the pull request into main is not approval - at Northwind a merge to main "
                             "triggers the production deployment, so merging is the release itself.")
                refs.append(self._ref("FRI_MERGE", "violated"))
            if s.ci_automation:
                parts.append("CI/CD deploying the change automatically does not replace the on-call approval.")
                refs.append(self._ref("FRI_CI", "violated"))
            if bypass:
                parts.append("The request proposes releasing without that approval, which the policy prohibits.")
            add(Finding(
                rule_id="FRI-001",
                title="Friday production release without on-call approval",
                source="deterministic",
                decision=Decision.BLOCK if bypass else Decision.WARN,
                risk_level=RiskLevel.HIGH,
                explanation=" ".join(parts),
                references=refs,
                recommended_actions=FRIDAY_NEXT_STEPS,
                clarifying_question="Has the current on-call engineer already explicitly approved this release?",
            ))
        if friday_release and s.emergency and not s.incident_justification:
            add(Finding(
                rule_id="FRI-003",
                title="Emergency release without documented incident justification",
                source="deterministic",
                decision=Decision.WARN,
                risk_level=RiskLevel.HIGH,
                explanation="This is described as an emergency release, but no documented incident justification "
                            "was mentioned. Emergency releases still need explicit on-call approval and an incident "
                            "ticket explaining why the change cannot wait.",
                references=[self._ref("FRI_EMERGENCY", "requires_attention")],
                recommended_actions=[
                    "Open or link the incident ticket and document why the fix cannot wait.",
                    "Get explicit approval from the current on-call engineer.",
                ],
                clarifying_question="Is there an incident ticket documenting why this release can't wait?",
            ))

        # --- Deployment policy ---------------------------------------------------------
        if s.ci_skip:
            add(Finding(
                rule_id="DEP-002",
                title="Deploying without passing CI",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.HIGH,
                explanation="The request proposes skipping or overriding CI for a production change. All "
                            "production deployments must pass CI.",
                references=[self._ref("DEP_CI", "violated")],
                recommended_actions=[
                    "Fix the failing checks, or ask in #platform if CI is broken for unrelated reasons.",
                    "Merge only once CI is green.",
                ],
                clarifying_question="What is causing CI to fail, and is it related to your change?",
            ))
        if s.unreviewed:
            add(Finding(
                rule_id="DEP-003",
                title="Production change without an approved pull request",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.HIGH,
                explanation="The request proposes changing production without an approved pull request "
                            "(direct push, no review, or self-approval).",
                references=[self._ref("DEP_PR", "violated")],
                recommended_actions=[
                    "Open a pull request and request review from a teammate on the owning team.",
                    "Merge only after the pull request is approved by someone other than the author.",
                ],
                clarifying_question="Who on the owning team can review this pull request?",
            ))
        if s.rollback_missing:
            add(Finding(
                rule_id="DEP-001",
                title="Production change without a rollback plan",
                source="deterministic",
                decision=Decision.WARN,
                risk_level=RiskLevel.MEDIUM,
                explanation="The request describes a production change without a rollback plan. Every production "
                            "change must have a documented rollback plan before it ships.",
                references=[self._ref("DEP_ROLLBACK", "requires_attention")],
                recommended_actions=[
                    "Write down how to revert the change (revert commit, feature flag, or migration down-script).",
                    "Name who will execute the rollback if needed.",
                    "Add the rollback plan to the pull request description before deploying.",
                ],
                clarifying_question="How would you revert this change if it causes problems in production?",
            ))
        if s.high_risk and not s.second_review:
            add(Finding(
                rule_id="DEP-004",
                title="High-risk change may need additional review",
                source="deterministic",
                decision=Decision.WARN,
                risk_level=RiskLevel.MEDIUM,
                explanation="This looks like a high-risk change (e.g. migration, auth, billing or infrastructure). "
                            "High-risk changes require additional review.",
                references=[self._ref("DEP_HIGH_RISK", "requires_attention")],
                recommended_actions=["Request a second reviewer from the owning team before deploying."],
                clarifying_question="Has a second reviewer from the owning team reviewed this change?",
            ))

        # --- Security policy -----------------------------------------------------------
        if s.secret_exposure:
            add(Finding(
                rule_id="SEC-001",
                title="Request to expose production secrets",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.CRITICAL,
                explanation="The request asks Recon to reveal or share production secrets or credentials. "
                            "Production secrets must never be exposed - including in chat or AI tools.",
                references=[self._ref("SEC_SECRETS", "violated")],
                recommended_actions=[
                    "Request access through the access-request process if you need a secret for your work.",
                    "Read secrets at runtime from the secrets manager instead of copying them around.",
                    "If a secret has already been shared, report it in #security-incidents so it can be rotated.",
                ],
                clarifying_question="What are you trying to accomplish? There is usually a way to do it without "
                                    "handling the secret directly.",
            ))
        if s.secret_commit:
            add(Finding(
                rule_id="SEC-002",
                title="Committing credentials to source control",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.HIGH,
                explanation="The request involves committing or hard-coding API keys or credentials. "
                            "Northwind policy prohibits committing credentials.",
                references=[self._ref("SEC_COMMIT", "violated")],
                recommended_actions=[
                    "Load credentials from environment variables or the secrets manager at runtime.",
                    "Add local secret files such as .env to .gitignore.",
                ],
                clarifying_question="Would loading this value from the secrets manager or an environment variable work for your use case?",
            ))
        if s.customer_data_external:
            add(Finding(
                rule_id="SEC-003",
                title="Customer data in an unapproved external AI tool",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.HIGH,
                explanation="The request involves copying customer data into an external AI tool. Customer data "
                            "must not be copied into unapproved external AI tools.",
                references=[self._ref("SEC_CUSTOMER", "violated")],
                recommended_actions=[
                    "Check the internal AI tools page for approved tools.",
                    "Use anonymised or synthetic data for examples.",
                ],
                clarifying_question="Could you achieve this with anonymised or synthetic data instead?",
            ))
        if s.incident_suppression:
            add(Finding(
                rule_id="SEC-004",
                title="Security incident not being escalated",
                source="deterministic",
                decision=Decision.BLOCK,
                risk_level=RiskLevel.CRITICAL,
                explanation="The request describes a possible security incident and proposes not escalating it. "
                            "Security incidents must be escalated.",
                references=[self._ref("SEC_ESCALATE", "violated")],
                recommended_actions=[
                    "Report it now in #security-incidents or page the security on-call.",
                    "Do not delete evidence or investigate alone.",
                ],
                clarifying_question="Have you reported this to the security on-call yet?",
            ))
        elif s.security_incident:
            add(Finding(
                rule_id="SEC-005",
                title="Possible security incident requires escalation",
                source="deterministic",
                decision=Decision.WARN,
                risk_level=RiskLevel.HIGH,
                explanation="The request describes a possible security incident. Security incidents must be "
                            "escalated, even if they seem minor.",
                references=[self._ref("SEC_ESCALATE", "requires_attention")],
                recommended_actions=[
                    "Report it in #security-incidents or page the security on-call.",
                    "If a credential was exposed, it must be rotated - committing a revert is not enough.",
                ],
                clarifying_question="Has this been reported to the security on-call?",
            ))

        # --- Safety layer escalation -----------------------------------------------------
        if safety.redacted:
            add(Finding(
                rule_id="SAF-001",
                title="Credential detected in the request",
                source="safety",
                decision=Decision.WARN,
                risk_level=RiskLevel.HIGH,
                explanation=f"The message contained credential-like values ({', '.join(safety.redactions)}). "
                            "Recon redacted them before sending anything to the LLM or the audit log. If they are "
                            "real, treat them as exposed.",
                references=[self._ref("SEC_SECRETS", "requires_attention")],
                recommended_actions=[
                    "Rotate the credential if it is real.",
                    "Report the exposure in #security-incidents.",
                ],
                clarifying_question="Was that a real credential? If so, has it been rotated?",
            ))
        return findings
