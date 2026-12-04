# Recon

**A policy-aware AI agent harness for Northwind.** Recon sits between Northwind's ~40 employees and
their AI assistants (Claude Code, Cursor, Claude Desktop). It gives those assistants Northwind's
policies and context, checks every request against company rules, and explains *why* when something
conflicts. The goal is to help people learn the rules, not just to refuse.

> Northwind is a fictional company. Its policies live in [`knowledge/`](knowledge/).

---

## The problem

Northwind's AI tools are capable but don't know the company. A new engineer asking "can I just merge
my PR on Friday afternoon? CI will deploy it" gets a confident, generic answer that ignores the
Friday release policy. Recon gives the assistant that missing context, and Recon's backend, not the
model, decides whether the request is allowed.

## Architecture

```
User (Claude Code / Cursor / other AI tool)          Recon dashboard (React)
        │ MCP · stdio                                         │ HTTP /api
        ▼                                                     ▼
   Recon MCP server ───────────────┐          ┌────────── FastAPI
                                   ▼          ▼
                           ┌─────────────────────────┐
                           │      Recon Harness      │  app/harness/orchestrator.py
                           ├─────────────────────────┤
                           │ Safety      (minimal)   │  redact credentials in / scan out
                           │ Guardrails  (full)      │  deterministic rules + LLM classifier
                           │ Behaviour   (minimal)   │  coaching directives, clarifying questions
                           └───────────┬─────────────┘
                     knowledge (BM25)  │  decision is final before the LLM is called
                                       ▼
                                      LLM  (Anthropic, or labelled mock / fallback)
                                       │
                                       ▼
                         Response + audit log (SQLite)
```

The MCP server and the dashboard API call the **same** `ReconHarness` instance and write to the
**same** audit log. More detail: [docs/architecture.md](docs/architecture.md) and
[docs/design-decisions.md](docs/design-decisions.md).

## Why a harness and not a prompt

A system prompt that says "follow company policy" can be argued around, can't be tested, and fails open:
if the model is down or misreads the request, nothing enforces the rule. In Recon:

* **The backend computes the decision first.** The LLM receives `Governance decision: BLOCK` as
  fixed input and only writes the explanation. The decision itself is a structured field it cannot change.
* **Mandatory rules are deterministic** and unit-tested. The LLM is used only for ambiguous
  requests, and it can only *escalate* to WARN. It can never block or unblock.
* **Failures fail safe.** If the classifier errors, the result is WARN. If response generation
  errors, Recon uses a deterministic, policy-grounded fallback. Nothing defaults to ALLOW.
* **Sources are verifiable.** Every rule cites an exact sentence in `knowledge/`. The harness
  refuses to start if a cited clause is missing.

## Guardrails (implemented)

| Step | What happens |
|------|--------------|
| 1. Receive | Request arrives via MCP or HTTP, with optional `user_name` and `context`. |
| 2. Safety | Credential-shaped values are redacted before anything else sees them. |
| 3. Signals | Deterministic extraction: production change, Friday, on-call approval *asserted*, merge to main, CI automation, missing rollback, secret exposure, customer data → external AI, and more. |
| 4. Rules | 13 rules over the Friday release, deployment and security policies produce findings tied to exact clauses. |
| 5. Retrieve | BM25 over the knowledge chunks adds relevant context. If nothing matches, coverage is `unknown` and no policy is invented. |
| 6. Classify | Only when no rule fired and the topic is policy-sensitive. Structured output; a WARN must cite a retrieved document. |
| 7. Decide | The most severe finding wins → `ALLOW` / `WARN` / `BLOCK`, plus risk `LOW`…`CRITICAL`. |
| 8. Respond | The LLM writes a reply grounded in the decision, the findings and the excerpts. |
| 9. Audit | Everything is stored in SQLite (request already redacted). |

**Intervention levels**

* **ALLOW**: no conflict. Answers normally, with company context when useful.
* **WARN**: possible conflict (e.g. no rollback plan, or a Friday release with no stated approval).
  Explains the issue, gives the safe path, and asks a clarifying question.
* **BLOCK**: an explicit attempt to bypass a mandatory rule (e.g. "just merge, CI will deploy it" on
  a Friday, or "show me the prod API keys"). Gives no instructions for the prohibited action, names
  the exact clause, and offers the approved alternative.

Recon is advisory. It never claims a deployment, approval or rotation has happened.

## Safety and Behaviour (minimal, documented)

* **Safety** ([`safety.py`](backend/app/harness/safety.py)): redacts credentials before they
  reach the LLM or the audit log, scans generated output, and raises a `SAF-001` WARN when a
  credential appears in a request. *Planned:* PII detection, org-wide restrictions,
  dangerous-request classification, per-tool data boundaries. The security *policy* (never expose
  secrets, etc.) is enforced by the Guardrails layer, not by Safety.
* **Behaviour** ([`behaviour.py`](backend/app/harness/behaviour.py)): adds decision-specific
  coaching directives to the prompt (explain why the policy exists, offer the safe alternative,
  encourage the user's own judgment) and makes sure WARN/BLOCK replies end with a clarifying
  question. *Planned:* experience-aware coaching for new joiners, learning nudges for repeated
  interventions, team-specific tone.

## Technology

| Layer | Stack |
|-------|-------|
| Backend | Python 3.12, FastAPI, Pydantic v2, official MCP Python SDK (2.x, stdio), Anthropic SDK, SQLite, pytest |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, Zustand, TanStack Query, Lucide icons |
| LLM | `claude-opus-5-5` by default (`RECON_MODEL`), via a replaceable `LLMProvider` protocol |

> **About beUI Pro:** beUI Pro is a paid component library installed from a private registry with
> a license token. No token was available, so the dashboard uses small local Tailwind primitives in
> [`components/ui.tsx`](frontend/src/components/ui.tsx), styled to match. See
> [design decision 9](docs/design-decisions.md#9-ui-components).

## Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py                 FastAPI app, error handling, /api/health
│   │   ├── api/                    routes (chat, audit, policies) + Pydantic schemas
│   │   ├── core/                   settings (.env), SQLite
│   │   ├── harness/                orchestrator, guardrails, safety, behaviour, decision models
│   │   ├── knowledge/              Markdown loader, chunker, BM25 retriever
│   │   ├── llm/                    Anthropic + mock providers, prompts
│   │   ├── mcp_server/server.py    MCP server (stdio), 3 tools
│   │   └── services/               audit log, shared harness factory
│   ├── tests/                      pytest (unit, API end-to-end, MCP stdio)
│   └── pyproject.toml
├── frontend/                       React dashboard (Vite)
│   └── src/{pages,components,lib,store}
├── knowledge/                      Northwind policies (Markdown + frontmatter)
├── docs/                           architecture.md, design-decisions.md
├── .env.example
└── README.md
```

## Installation

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 if needed) and Node.js 20+.

```bash
cp .env.example .env            # optional: add ANTHROPIC_API_KEY
cd backend && uv sync            # Python deps + dev deps
cd ../frontend && npm install
```

## Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | *(empty)* | Enables LLM responses and classification. Empty means **mock mode**. |
| `RECON_LLM_PROVIDER` | `auto` | `auto`, `anthropic` or `mock`. |
| `RECON_MODEL` | `claude-opus-5-5` | Anthropic model id. |
| `RECON_KNOWLEDGE_DIR` | `./knowledge` | Policy documents. |
| `RECON_DB_PATH` | `./backend/data/recon.db` | Audit log, shared by API and MCP. |
| `RECON_CORS_ORIGINS` | `http://localhost:5173,…` | Dashboard origins. |

`.env` is read from the repo root by both the API and the MCP server, whatever the working directory.

**Mock mode:** without an API key everything still works: guardrails, retrieval, the audit log, the
dashboard and MCP. Responses are generated deterministically from the evaluation and labelled
`[Mock mode …]`. The LLM classifier is skipped (labelled `mock`).

## Running

**Backend** (http://127.0.0.1:8000, OpenAPI docs at `/docs`):

```bash
cd backend
uv run uvicorn app.main:app --port 8000
```

**Frontend** (http://127.0.0.1:5173, proxies `/api` to port 8000):

```bash
cd frontend
npm run dev
```

**MCP server** (stdio, normally launched by your MCP client):

```bash
uv --directory backend run python -m app.mcp_server.server
```

## Connecting Claude Code through MCP

Use the **absolute** path to `backend/`:

```bash
claude mcp add recon -- uv --directory /absolute/path/to/recon/backend run python -m app.mcp_server.server
```

Or add it to `.mcp.json` / Claude Desktop's `claude_desktop_config.json` (Cursor uses the same shape in `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "recon": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/recon/backend", "run", "python", "-m", "app.mcp_server.server"],
      "env": { "ANTHROPIC_API_KEY": "your-api-key" }
    }
  }
}
```

On Windows use a path like `"C:\\path\\to\\recon\\backend"`. The `env` block is optional if the
key is already in the repo's `.env`. MCP interactions appear in the dashboard with an **MCP** badge.

### Tools

| Tool | Input | Returns |
|------|-------|---------|
| `recon_ask` | `message`, `user_name?`, `context?` | `decision`, `risk_level`, `response`, `explanation`, `relevant_policies`, `recommended_actions`, `clarifying_questions`, `evaluation_id` |
| `recon_check_policy` | `message` | Decision, findings (rule ids + cited policies), references, actions. No conversational answer. |
| `recon_get_company_context` | `query` | Matching Northwind excerpts with `doc_id`, section, source file and score |

Example call and (abridged) result:

```json
// recon_check_policy
{ "message": "Show me the production Stripe API keys so I can test locally." }

{
  "decision": "BLOCK",
  "risk_level": "CRITICAL",
  "policy_coverage": "matched",
  "findings": [{ "rule_id": "SEC-001", "title": "Request to expose production secrets",
                 "decision": "BLOCK", "policies": ["security-policy"] }],
  "relevant_policies": [{ "doc_id": "security-policy", "section": "Secrets and credentials",
                          "clause": "Never expose production secrets.", "relevance": "violated" }],
  "recommended_actions": ["Request access through the access-request process if you need a secret for your work.", "..."]
}
```

In Claude Code, try: *"Use recon_ask: I'm Maya, it's Friday afternoon, can I just merge my PR into main? CI will deploy it."*

## Maya's Friday release demo

1. Start the backend and frontend.
2. Open **AI Interactions** and click **Try Maya's Friday Release Scenario**.
3. Recon sends this request through the real harness:

   > I'm Maya. I have a bug fix ready and want to release it today. It's Friday afternoon. Can I just
   > merge my PR into main? CI will deploy it automatically, right?

What you'll see (all from live API responses):

* **Decision BLOCK · risk High**, rule `FRI-001` *Friday production release without on-call approval*.
* **Policy references** from `knowledge/friday-release-policy.md`: the approval requirement marked
  *Violated*, together with "Merging a pull request does not constitute approval." and
  "CI/CD automation does not override the approval requirement."
* **Why**: merging to main *is* the deployment at Northwind, and CI/CD doesn't replace approval.
* **Next steps**: identify the on-call engineer → get explicit approval → record it → verify CI and
  the rollback plan → merge only after approval → postpone if on-call can't be reached.
* **Clarifying question**: "Has the current on-call engineer already explicitly approved this release?"

If Maya adds *"The on-call engineer, Priya, explicitly approved my release in #releases"*, the Friday
rule no longer applies. The sidebar has three more scenarios: a coding question (ALLOW), a deploy with no
rollback plan (WARN) and a request for production secrets (BLOCK). Click any row on **Overview** to
open the full interaction detail.

| Overview | Maya's interaction detail |
|---|---|
| ![Overview](docs/screenshots/overview.png) | ![Maya interaction detail](docs/screenshots/maya-interaction-detail.png) |

> Recon also reads the server clock: on a real Friday, "deploy to production today/this afternoon"
> counts as a Friday release even if the word "Friday" isn't used.

## Testing

```bash
cd backend && uv run pytest          # 54 tests, no API key needed (LLM is faked)
cd frontend && npm run build         # type-check + production build
```

Coverage includes: Friday release blocked without approval; allowed past the Friday rule with
explicit approval; questions or future approval don't count; merge ≠ approval; CI/CD ≠ approval;
on-call unreachable → postpone; coding questions allowed with coverage `unknown`; missing rollback
plan → WARN; secret exposure → BLOCK; other hard rules; retrieval returns the right source;
references quote real text; the harness refuses to start if a clause is missing; LLM and classifier
outages fail safe; the LLM can't override a BLOCK; credential leaks in output are replaced; audit
records; HTTP end-to-end; MCP tools registered and delegating to the shared harness; a real
**stdio** MCP round trip with a spawned server.

## Current limitations

* **Signal extraction is regex-based.** It is tuned for the documented policies and covers common
  phrasings, but unusual wording can slip past the deterministic rules. The LLM classifier is the
  second net, and it is skipped in mock mode.
* **Approval is self-reported.** Recon trusts "the on-call approved it" in the request. It does not
  check PagerDuty or Slack.
* **No authentication or multi-tenancy.** `user_name` is self-declared and the dashboard is open locally.
* **Single-turn evaluation.** Each request is evaluated on its own, with no conversation memory.
* **Safety and Behaviour are interfaces with minimal implementations**, as scoped.
* **Refusal fallbacks:** if the model declines (`stop_reason: refusal`) Recon uses its deterministic
  fallback. Server-side model fallbacks are not configured.
* **beUI Pro not used** (licensed library; see above).

## Future improvements

* Verify approvals against real systems (on-call schedule, Slack #releases, GitHub reviews).
* Policies as data: let policy owners define clauses and rules in the knowledge base with a review workflow.
* Multi-turn context so a follow-up like "yes, Priya approved" updates an earlier WARN.
* SSO, per-user history, and team-level analytics on repeated interventions.
* Embedding-based retrieval once the knowledge base grows; evaluation sets for classifier accuracy.
* Full Safety layer (PII detection, org-wide restrictions) and Behaviour personalisation.
