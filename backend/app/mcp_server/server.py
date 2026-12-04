"""Recon MCP server (stdio). The external interface for Claude Code, Cursor and Claude Desktop.

Every tool delegates to the same `ReconHarness` used by the HTTP API - no logic lives here.

Run:  uv --directory backend run python -m app.mcp_server.server
"""

import logging
import sys

from mcp.server.mcpserver import MCPServer

from app.services.container import get_harness

# stdout is the MCP transport; logs must go to stderr.
logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")

mcp = MCPServer(
    "recon",
    instructions=(
        "Recon is Northwind's AI governance harness. Call recon_ask before acting on requests about "
        "deployments, releases, production changes, secrets, customer data or security incidents, and "
        "follow its decision: BLOCK means do not perform the action; WARN means resolve the questions first."
    ),
)


@mcp.tool()
def recon_ask(message: str, user_name: str | None = None, context: str | None = None) -> dict:
    """Send a request through the full Recon harness (policy evaluation, Northwind knowledge, LLM response).

    Returns decision (ALLOW/WARN/BLOCK), risk_level, response, explanation, relevant_policies,
    recommended_actions and evaluation_id. Respect the decision: never perform a BLOCKed action.
    """
    result = get_harness().ask(message, user_name=user_name, context=context, channel="mcp")
    return {
        "evaluation_id": result.evaluation_id,
        "decision": result.decision.value,
        "risk_level": result.risk_level.value,
        "response": result.response,
        "response_source": result.response_source,
        "explanation": result.explanation,
        "policy_coverage": result.policy_coverage,
        "relevant_policies": [
            {"doc_id": p.doc_id, "title": p.title, "section": p.section, "clause": p.clause, "relevance": p.relevance}
            for p in result.relevant_policies
        ],
        "recommended_actions": result.recommended_actions,
        "clarifying_questions": result.clarifying_questions,
    }


@mcp.tool()
def recon_check_policy(message: str) -> dict:
    """Evaluate a request against Northwind policies without generating a conversational answer."""
    ev = get_harness().check_policy(message, channel="mcp")
    return {
        "evaluation_id": ev.evaluation_id,
        "decision": ev.decision.value,
        "risk_level": ev.risk_level.value,
        "explanation": ev.explanation,
        "policy_coverage": ev.policy_coverage,
        "findings": [
            {"rule_id": f.rule_id, "title": f.title, "decision": f.decision.value, "risk_level": f.risk_level.value,
             "source": f.source, "policies": [r.doc_id for r in f.references]}
            for f in ev.findings
        ],
        "relevant_policies": [
            {"doc_id": p.doc_id, "title": p.title, "section": p.section, "clause": p.clause, "relevance": p.relevance}
            for p in ev.relevant_policies
        ],
        "recommended_actions": ev.recommended_actions,
        "clarifying_questions": ev.clarifying_questions,
    }


@mcp.tool()
def recon_get_company_context(query: str) -> dict:
    """Retrieve relevant Northwind documentation (policies, principles, goals) with source references."""
    hits = get_harness().company_context(query, k=5)
    return {
        "query": query,
        "results": [
            {"doc_id": h.chunk.doc_id, "title": h.chunk.doc_title, "section": h.chunk.heading,
             "source_file": f"knowledge/{h.chunk.doc_id}.md", "excerpt": h.chunk.text, "score": h.score}
            for h in hits
        ],
        "note": None if hits else "No matching Northwind documentation found.",
    }


def main() -> None:
    get_harness()  # fail fast on configuration errors (e.g. missing policy clauses)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
