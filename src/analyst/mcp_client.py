"""Load the agent's tools from the MCP server instead of calling Python functions directly.

The agent then talks to the database only through the MCP protocol: the same server
could run on another machine, or be swapped for any other MCP server.
"""

from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from analyst.config import ROOT


@asynccontextmanager
async def mcp_tools(db_path: str | Path | None = None):
    """Start `python -m analyst.mcp_server` over stdio and yield its tools as LangChain tools."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), env.get("PYTHONPATH")]))
    if db_path:
        env["DB_PATH"] = str(db_path)
    client = MultiServerMCPClient(
        {"shop": {"transport": "stdio", "command": sys.executable, "args": ["-m", "analyst.mcp_server"], "env": env}}
    )
    async with client.session("shop") as session:  # one server process for the whole agent run
        yield await load_mcp_tools(session)
