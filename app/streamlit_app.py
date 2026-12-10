"""Chat with the shop database.

Run locally:  streamlit run app/streamlit_app.py
On Streamlit Community Cloud, add LLM_BASE_URL / LLM_API_KEY / LLM_MODEL in the app's Secrets.
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402


def copy_secrets_to_env() -> None:
    try:
        for key, value in st.secrets.items():
            if isinstance(value, str):
                os.environ.setdefault(key, value)
    except Exception:  # no secrets file locally
        pass


copy_secrets_to_env()

from analyst.agent import AgentResult, arun_agent, build_agent, make_langchain_tools, run_agent  # noqa: E402
from analyst.config import Settings  # noqa: E402
from analyst.db import QueryError, ReadOnlyDatabase  # noqa: E402
from analyst.llm import make_llm  # noqa: E402
from analyst.mcp_client import mcp_tools  # noqa: E402
from analyst.sample_db import build_database  # noqa: E402
from analyst.sql_guard import UnsafeQueryError  # noqa: E402
from analyst.tools import AnalystTools  # noqa: E402

SAMPLES = [
    "What was total revenue in 2025?",
    "Which product category had the highest revenue in 2025?",
    "Show a line chart of monthly revenue in 2025.",
    "Who are the top 3 customers by total revenue?",
]

st.set_page_config(page_title="AI Data Analyst", layout="wide")


@st.cache_resource(show_spinner="Preparing the database...")
def get_resources() -> tuple[Settings, ReadOnlyDatabase]:
    settings = Settings.from_env()
    if not settings.db_path.exists():
        build_database(settings.db_path)
    return settings, ReadOnlyDatabase(settings.db_path, settings.max_rows, settings.query_timeout_s)


settings, db = get_resources()
llm = make_llm(settings)


def ask_agent(question: str, transport: str, use_glossary: bool) -> AgentResult:
    if transport == "MCP server":

        async def over_mcp() -> AgentResult:
            async with mcp_tools(settings.db_path) as tools:
                return await arun_agent(build_agent(llm, tools, use_glossary), question, settings.max_steps)

        return asyncio.run(over_mcp())
    core = AnalystTools(db, settings.output_dir, settings.display_rows)
    return run_agent(build_agent(llm, make_langchain_tools(core), use_glossary), question, settings.max_steps)


def show_table(sql: str) -> None:
    try:
        result = db.query(sql, max_rows=500)
    except UnsafeQueryError as error:
        st.error(f"Blocked by the SQL guard: {error}")
        return
    except QueryError as error:
        st.error(f"SQLite error: {error}")
        return
    st.dataframe(pd.DataFrame(result.rows, columns=result.columns), width="stretch", hide_index=True)
    st.caption(f"{len(result.rows)} rows in {result.elapsed_ms:.0f} ms" + (" (truncated)" if result.truncated else ""))


with st.sidebar:
    st.header("Settings")
    transport = st.radio("Tools", ["In-process", "MCP server"], help="MCP runs the tools in a separate server process")
    use_glossary = st.toggle("Give the agent business definitions", value=True)
    st.divider()
    st.caption(f"LLM: {settings.llm_model or 'not configured'}")
    st.caption("Tables: " + ", ".join(f"{t['table']} ({t['rows']:,})" for t in db.tables()))

st.title("AI Data Analyst")
st.write(
    "Ask a business question in plain English. The agent explores the schema, writes SQL, "
    "fixes its own errors and answers with the query it used. The database is read-only."
)

tab_agent, tab_sql = st.tabs(["Ask the agent", "SQL playground"])

with tab_agent:
    if llm is None:
        st.info(
            "No LLM configured. Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL (see .env.example). "
            "The SQL playground works without one."
        )
    columns = st.columns(len(SAMPLES))
    for column, sample in zip(columns, SAMPLES, strict=True):
        if column.button(sample, width="stretch", disabled=llm is None):
            st.session_state.question = sample
    question = st.text_input("Your question", key="question")
    if st.button("Ask", type="primary", disabled=llm is None or not question):
        with st.spinner("Thinking, querying, checking..."):
            result = ask_agent(question, transport, use_glossary)
        st.markdown(result.answer)
        successful = [c for c in result.tool_calls if c.name == "run_sql" and c.output.lstrip().startswith("{")]
        if successful:
            show_table(successful[-1].args["query"])
        for call in result.tool_calls:
            match = re.match(r"Chart saved to (.+)", call.output)
            if match and Path(match.group(1)).exists():
                st.image(match.group(1))
        st.caption(
            f"{len(result.tool_calls)} tool calls · {result.latency_ms / 1000:.1f} s · "
            f"{result.usage.get('total_tokens', 0)} tokens"
            + (" · stopped at step limit" if result.stopped_early else "")
        )
        with st.expander("Agent steps"):
            for i, call in enumerate(result.tool_calls, start=1):
                st.markdown(f"**{i}. {call.name}**")
                st.code(call.args.get("query") or str(call.args), language="sql" if "query" in call.args else None)
                st.text(call.output[:800])

with tab_sql:
    sql = st.text_area(
        "Read-only SQL", value="SELECT category, COUNT(*) AS products\nFROM products\nGROUP BY category", height=140
    )
    if st.button("Run query"):
        show_table(sql)
