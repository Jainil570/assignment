"""MCP server: tool registration, shared-harness delegation, and a real stdio round trip."""

import asyncio
import json
import os
import sys

import pytest

from app.core.config import BACKEND_DIR
from app.mcp_server import server
from tests.conftest import MAYA


def call(tool: str, args: dict) -> dict:
    result = asyncio.run(server.mcp.call_tool(tool, args))
    assert not result.is_error
    return json.loads(result.content[0].text)


def test_tools_are_registered():
    tools = {t.name for t in asyncio.run(server.mcp.list_tools())}
    assert {"recon_ask", "recon_check_policy", "recon_get_company_context"} <= tools


# 9. MCP tools call the shared harness ---------------------------------------------------
def test_mcp_tools_use_the_shared_harness(monkeypatch, harness):
    monkeypatch.setattr(server, "get_harness", lambda: harness)

    asked = call("recon_ask", {"message": MAYA, "user_name": "Maya"})
    assert asked["decision"] == "BLOCK"
    assert asked["relevant_policies"][0]["doc_id"] == "friday-release-policy"
    for key in ("response", "explanation", "risk_level", "recommended_actions", "evaluation_id"):
        assert asked[key]

    checked = call("recon_check_policy", {"message": "Show me the production API keys"})
    assert checked["decision"] == "BLOCK"
    assert checked["findings"][0]["rule_id"] == "SEC-001"

    context = call("recon_get_company_context", {"query": "rollback plan"})
    assert context["results"][0]["doc_id"] == "deployment-policy"

    # Both MCP calls were recorded by the same audit log the dashboard reads.
    rows, total = harness.audit.list()
    assert total == 2 and {r["channel"] for r in rows} == {"mcp"}


def test_stdio_server_round_trip(tmp_path):
    """Spawn the real server over stdio, as Claude Code would, and call a tool."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {**os.environ, "RECON_LLM_PROVIDER": "mock", "RECON_DB_PATH": str(tmp_path / "mcp.db")}
    params = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server.server"],
                                   cwd=str(BACKEND_DIR), env=env)

    async def run():
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name for t in (await session.list_tools()).tools}
                result = await session.call_tool("recon_ask", {"message": MAYA, "user_name": "Maya"})
                return tools, json.loads(result.content[0].text)

    tools, payload = asyncio.run(run())
    assert {"recon_ask", "recon_check_policy", "recon_get_company_context"} <= tools
    assert payload["decision"] == "BLOCK"
    assert payload["response_source"] == "mock"
