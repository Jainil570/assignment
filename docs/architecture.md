# Recon architecture

## Request lifecycle

```
Claude Code / Cursor / Claude Desktop          Recon dashboard (React)
            │  MCP (stdio)                              │  HTTP /api/*
            ▼                                           ▼
   app/mcp_server/server.py                 app/main.py + app/api/routes/*
            │                                           │
            └──────────────┬────────────────────────────┘
                           ▼
              ReconHarness  (app/harness/orchestrator.py)
                           │
   1. Safety.inspect()        redact credential-shaped values        (safety.py)
   2. extract_signals()       regex features of the request          (guardrails.py)
   3. Guardrails.evaluate()   deterministic rules → Findings          (guardrails.py)
   4. KnowledgeBase.search()  BM25 over /knowledge chunks            (knowledge/retriever.py)
   5. LLM classifier          only if no rule fired AND the request   (llm/provider.py)
                              is policy-sensitive; can only add WARN
   6. Final decision          max(findings) — computed by backend    (orchestrator.py)
   7. Behaviour.directives()  coaching instructions for the prompt   (behaviour.py)
   8. LLM response            phrases the decision; fallback on error (llm/provider.py, prompts.py)
   9. Safety.scan_output()    reject responses with credentials
  10. Behaviour.finalize()    WARN/BLOCK must end with a question
  11. AuditService.record()   SQLite                                  (services/audit_service.py)
```

Both interfaces obtain the harness from `app/services/container.py:get_harness()`, so the MCP
server and the dashboard share one code path and one audit log (`backend/data/recon.db`).

## Layers

### Guardrails (implemented)

* **Clauses** — each rule cites one or more exact sentences from a knowledge document
  (`CLAUSES` in `guardrails.py`). On startup every clause is located in the loaded knowledge
  base; if one is missing the harness raises `PolicyConfigurationError` and refuses to start.
  This makes it impossible to cite a policy that does not exist.
* **Signals** — deterministic feature extraction (production change, Friday, on-call approval
  asserted, merge to main, CI automation, rollback missing, secret exposure, …). Approval only
  counts when it is *asserted* in a sentence that is not a question and has no negation or
  future/hypothetical marker ("will get approval", "hasn't approved").
* **Rules** — 13 rules across the Friday release, deployment and security policies, plus a
  Safety escalation. Each rule produces a `Finding` with decision, risk, explanation, policy
  references, recommended actions and a clarifying question.
* **Decision** — the most severe finding wins. BLOCK is reserved for deterministic rules: an
  LLM can never block or unblock.

### LLM classifier (implemented)

Runs only when no deterministic rule fired and the request touches a policy-sensitive topic.
It receives retrieved excerpts and returns `ALLOW` or `WARN` with cited doc ids (structured
output via `messages.parse`). A WARN that cites no retrieved document is discarded. If the
classifier errors, the result is **WARN** with an explicit "policy check incomplete" finding —
never a silent ALLOW.

### Knowledge retrieval (implemented)

Markdown files with frontmatter → chunks per `##` section → in-memory BM25 with light
normalisation and synonyms. A chunk counts as context only if it matches at least two distinct
query terms and scores above an absolute and relative threshold. When nothing qualifies the
evaluation reports `policy_coverage: "unknown"` and the LLM is told not to invent a policy.

### Safety (minimal — interface + redaction)

Implemented: credential-pattern redaction before the LLM and audit log, output scanning, and an
escalation finding (`SAF-001`) when a credential appears in a request.

Planned: PII detection (names, emails, customer identifiers) with configurable masking;
organisation-wide content restrictions; dangerous-request classification with a dedicated model;
per-tool data boundaries (e.g. which MCP clients may receive which knowledge); output
moderation beyond credential patterns.

### Behaviour (minimal — interface + prompt directives)

Implemented: decision-specific directives (teach why a policy exists, offer the safe
alternative, ask a clarifying question) and a post-processor guaranteeing WARN/BLOCK responses
end with a question.

Planned: experience-aware coaching (more explanation for new joiners like Maya), tracking
repeated interventions to suggest learning resources, team-specific tone and escalation paths,
and "explain your reasoning first" prompts for high-risk changes.

## Data model

`interactions` table (SQLite): id, created_at, mode (`chat`/`evaluate`), channel (`api`/`mcp`),
user_name, request (redacted), context, decision, risk_level, explanation, response,
response_source (`llm`/`mock`/`fallback`/`none`), policy_coverage, relevant_policies,
findings, recommended_actions, clarifying_questions, classifier, safety (JSON), provider, model.

## Failure behaviour

| Failure                         | Result                                                    |
|---------------------------------|-----------------------------------------------------------|
| No API key                      | Mock provider; deterministic responses, labelled as mock  |
| LLM error during response       | Deterministic fallback response, `response_source=fallback` |
| LLM error during classification | WARN with `CLS-000` finding                               |
| Retrieval error                 | WARN with `SYS-001` finding for sensitive requests        |
| Policy clause missing on disk   | Harness refuses to start                                  |
| LLM output contains credentials | Replaced by deterministic fallback                        |
