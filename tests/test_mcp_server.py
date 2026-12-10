"""The MCP server, tested in memory and over a real stdio connection."""

import asyncio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from analyst import mcp_server
from analyst.mcp_client import mcp_tools


def _text(result) -> str:
    return "".join(block.text for block in result.content if getattr(block, "type", "") == "text")


def test_mcp_server_tools_in_memory(db_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(db_path))
    mcp_server.core.cache_clear()

    async def scenario():
        async with create_connected_server_and_client_session(mcp_server.mcp._mcp_server) as session:
            names = {tool.name for tool in (await session.list_tools()).tools}
            ok = await session.call_tool("run_sql", {"query": "SELECT COUNT(*) AS n FROM customers"})
            blocked = await session.call_tool("run_sql", {"query": "DELETE FROM customers"})
            return names, _text(ok), _text(blocked)

    names, ok, blocked = asyncio.run(scenario())
    mcp_server.core.cache_clear()
    assert names == {"list_tables", "describe_table", "run_sql", "make_chart"}
    assert json.loads(ok)["rows"] == [[400]]
    assert blocked.startswith("BLOCKED")


def test_agent_side_loads_tools_over_stdio(db_path):
    async def scenario():
        async with mcp_tools(db_path) as tools:
            by_name = {tool.name: tool for tool in tools}
            output = await by_name["run_sql"].ainvoke({"query": "SELECT COUNT(*) FROM products"})
            return sorted(by_name), output

    names, output = asyncio.run(scenario())
    assert names == ["describe_table", "list_tables", "make_chart", "run_sql"]
    text = output if isinstance(output, str) else json.dumps(output)
    assert "40" in text
