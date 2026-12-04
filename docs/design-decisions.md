# Design decisions

Short records of the choices that shape Recon. Each one lists the alternative we rejected.

## 1. The backend decides; the LLM phrases

The ALLOW/WARN/BLOCK decision is computed before the LLM writes anything and is passed to it
as a fixed input. The LLM cannot change it, and the dashboard and MCP results show the decision
from structured fields, not from model text.
*Rejected:* a system prompt that asks the model to follow policies. It is easy to get around
with phrasing, it can't be tested, and it fails open when the model is unavailable.

## 2. Deterministic rules for explicit requirements, LLM for ambiguity

Mandatory clauses ("Friday releases require on-call approval", "never expose production
secrets") are matched with deterministic rules that have unit tests. The LLM classifier handles only
policy-sensitive requests that no rule matched, and it can only escalate to WARN.
*Rejected:* using the LLM for every decision. The cost and latency are high, the results vary
between runs, and the system would fail open when the LLM fails.

## 3. Rules cite exact clauses, validated at startup

Every rule references verbatim policy text. The harness refuses to start if that text is not
in `/knowledge`, so Recon cannot cite a policy that doesn't exist.
*Rejected:* rule descriptions written in code. These drift away from the actual policy documents.

## 4. Fail safe, never fail open

Classifier or retrieval failures produce WARN with an explicit explanation. If response
generation fails, Recon uses a deterministic, policy-grounded fallback response.
*Rejected:* skipping a failed check and continuing.

## 5. BM25 instead of embeddings

There are five short documents. Dependency-free BM25 is deterministic, fast, easy to inspect
(scores are shown in the UI) and needs no vector store or embedding API.
*Revisit when:* the knowledge base grows to hundreds of documents, or users phrase requests
very differently from the policy text.

## 6. One harness, two interfaces

The MCP server and the FastAPI app call the same `ReconHarness` from the same factory and write
to the same audit log. The MCP server contains no logic of its own.

## 7. SQLite and stdlib `sqlite3`

There is one table, it is append-heavy, and Recon runs locally. An ORM and migrations would add
weight without much benefit at this size.

## 8. Mock mode is clearly labelled

Without an API key, Recon still runs end to end. Responses carry a "[Mock mode …]" banner, the
dashboard shows a mock-mode notice, and `response_source` is `mock`. Every outcome in the
demo comes from real harness logic; nothing is hardcoded.

## 9. UI components

The brief asked for beUI Pro components. beUI Pro is a paid library installed from a private
registry with a license token (`BEUI_PRO_TOKEN`), and no token was available. The dashboard
therefore uses small local primitives (`frontend/src/components/ui.tsx`) built with Tailwind v4
and Lucide icons, in a similar neutral style. Swapping in beUI Pro's Data Table, Command
Palette or Agent components later only affects the presentation layer.

## 10. No router library

There are five pages and one drawer. Zustand holds the current page and selected interaction,
synced to the URL hash so refresh and the back button work. React Router would be added if
nested routes are needed.
