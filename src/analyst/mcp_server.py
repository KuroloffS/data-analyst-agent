"""MCP server exposing the shop database as four read-only tools.

Any MCP client can use it: this project's agent, Claude Desktop, IDE assistants...
Run (stdio transport):  python -m analyst.mcp_server

Claude Desktop config (claude_desktop_config.json):
{
  "mcpServers": {
    "shop-analyst": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "analyst.mcp_server"],
      "env": {"PYTHONPATH": "/absolute/path/to/repo/src", "DB_PATH": "/absolute/path/to/repo/data/shop.db"}
    }
  }
}
"""

from __future__ import annotations

from functools import lru_cache

from mcp.server.fastmcp import FastMCP

from analyst.config import Settings
from analyst.db import ReadOnlyDatabase
from analyst.tools import AnalystTools

mcp = FastMCP(
    "shop-analyst",
    instructions=(
        "Read-only SQL access to an online shop database (customers, products, orders, order_items). "
        "Call list_tables and describe_table before writing SQL. Only SELECT queries are allowed."
    ),
)


@lru_cache(maxsize=1)
def core() -> AnalystTools:
    settings = Settings.from_env()
    db = ReadOnlyDatabase(settings.db_path, settings.max_rows, settings.query_timeout_s)
    return AnalystTools(db, settings.output_dir, settings.display_rows)


@mcp.tool()
def list_tables() -> str:
    """List the tables in the shop database with their row counts."""
    return core().list_tables()


@mcp.tool()
def describe_table(table_name: str) -> str:
    """Show the columns, types, foreign keys and 3 example rows of one table."""
    return core().describe_table(table_name)


@mcp.tool()
def run_sql(query: str) -> str:
    """Run ONE read-only SQLite SELECT query. Returns JSON with columns and up to 50 rows."""
    return core().run_sql(query)


@mcp.tool()
def make_chart(query: str, chart_type: str = "bar", title: str = "") -> str:
    """Run a SELECT returning two columns (label, numeric value) and save a bar or line chart as PNG."""
    return core().make_chart(query, chart_type, title)


def main() -> None:
    mcp.run()  # stdio transport


if __name__ == "__main__":
    main()
