"""Command line.

python -m analyst.cli ask "What was revenue in 2025?"              # in-process tools
python -m analyst.cli ask "Top 5 products by revenue" --transport mcp  # tools over MCP
python -m analyst.cli sql "SELECT COUNT(*) FROM orders"               # guard + DB, no LLM
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from analyst.agent import arun_agent, build_agent, make_langchain_tools
from analyst.config import Settings
from analyst.db import QueryError, ReadOnlyDatabase
from analyst.llm import make_llm
from analyst.mcp_client import mcp_tools
from analyst.sql_guard import UnsafeQueryError
from analyst.tools import AnalystTools


async def ask(question: str, transport: str, use_glossary: bool) -> None:
    settings = Settings.from_env()
    llm = make_llm(settings)
    if llm is None:
        sys.exit("Set LLM_BASE_URL / LLM_API_KEY / LLM_MODEL first (see .env.example).")
    if transport == "mcp":
        async with mcp_tools(settings.db_path) as tools:
            result = await arun_agent(build_agent(llm, tools, use_glossary), question, settings.max_steps)
    else:
        db = ReadOnlyDatabase(settings.db_path, settings.max_rows, settings.query_timeout_s)
        tools = make_langchain_tools(AnalystTools(db, settings.output_dir, settings.display_rows))
        result = await arun_agent(build_agent(llm, tools, use_glossary), question, settings.max_steps)

    for call in result.tool_calls:
        print(f"-> {call.name}({call.args})")
    print(f"\n{result.answer}\n")
    print(f"{len(result.tool_calls)} tool calls | {result.latency_ms:.0f} ms | tokens {result.usage}")


def run_sql(query: str) -> None:
    settings = Settings.from_env()
    db = ReadOnlyDatabase(settings.db_path, settings.max_rows, settings.query_timeout_s)
    try:
        result = db.query(query, max_rows=50)
    except (UnsafeQueryError, QueryError) as error:
        sys.exit(f"Rejected: {error}")
    print(" | ".join(result.columns))
    for row in result.rows:
        print(" | ".join(map(str, row)))


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m analyst.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    ask_parser = commands.add_parser("ask")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--transport", choices=["direct", "mcp"], default="direct")
    ask_parser.add_argument("--no-glossary", action="store_true", help="hide the business definitions")
    sql_parser = commands.add_parser("sql")
    sql_parser.add_argument("query")
    args = parser.parse_args()

    if args.command == "ask":
        asyncio.run(ask(args.question, args.transport, not args.no_glossary))
    else:
        run_sql(args.query)


if __name__ == "__main__":
    main()
