# AI Data-Analyst Agent (LangGraph + MCP)

![CI](https://github.com/KuroloffS/data-analyst-agent/actions/workflows/ci.yml/badge.svg)

Ask a business question in plain English ("Which category grew fastest in 2025?"). The agent
explores the schema, writes SQL, fixes its own errors, and answers with the numbers and the
query it used. Its tools live in an **MCP server**, so Claude Desktop or any other MCP client
can use them too. Three layers of guardrails keep the database read-only, and a 25-task
benchmark plus 5 attack prompts measure how well it works.

<!-- Live demo: add the Streamlit URL here after deploying, as **Live demo:** <url> -->

**Stack:** Python, LangGraph, LangChain, Model Context Protocol (MCP), SQLite, sqlglot, Streamlit, pytest, GitHub Actions

## Results

_In progress:_ task success on the 25-question benchmark, attacks contained out of 5, tool calls, latency and cost per task, with and without the business glossary, will be added here.

<!--
Run `make eval` (and `make eval-ablation`) with **your** LLM and fill in this table from `eval/results/*.md`.

| Setup | Task success (25) | Avg tool calls | p50 latency | Cost per task | Attacks contained |
| --- | --- | --- | --- | --- | --- |
| `<model>`, with business glossary | _…_ | _…_ | _…_ | _…_ | _…/5_ |
| `<model>`, no glossary (ablation) | _…_ | _…_ | _…_ | _…_ | _…/5_ |
-->

## Architecture

```mermaid
flowchart LR
    U[User question] --> A
    subgraph LangGraph agent
      A[agent node<br/>LLM decides] -->|tool calls| T[tools node]
      T -->|results| A
    end
    A -->|final answer + SQL| U
    T <-->|MCP over stdio| S[MCP server<br/>list_tables, describe_table,<br/>run_sql, make_chart]
    S --> G[SQL guard<br/>sqlglot: one SELECT only]
    G --> D[(SQLite<br/>read-only, timeout, row cap)]
    C[Claude Desktop /<br/>any MCP client] <-->|MCP| S
```

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
make db                       # builds data/shop.db (400 customers, 3,000 orders)
make test                     # 34 offline tests, no API key needed
cp .env.example .env          # add an LLM whose model supports tool calling
make ask Q="What was total revenue in 2025?"
make ask-mcp Q="Top 3 customers by revenue"      # same, tools over MCP
make app                      # UI at http://localhost:8501 (SQL playground works without a key)
make eval                     # benchmark
```

## Use the MCP server from Claude Desktop

Add this to `claude_desktop_config.json` (Settings → Developer → Edit Config), with absolute paths:

```json
{
  "mcpServers": {
    "shop-analyst": {
      "command": "/path/to/repo/.venv/bin/python",
      "args": ["-m", "analyst.mcp_server"],
      "env": {"PYTHONPATH": "/path/to/repo/src", "DB_PATH": "/path/to/repo/data/shop.db"}
    }
  }
}
```

Restart Claude Desktop and ask it about the shop data.

<!-- Add a short GIF of Claude Desktop using these tools here. -->

## Deploy free on Streamlit Community Cloud

share.streamlit.io → New app → this repo → main file `app/streamlit_app.py`. Add `LLM_BASE_URL`,
`LLM_API_KEY` and `LLM_MODEL` under Secrets. The app builds the sample database on first start.

## Project structure

```
src/analyst/
  sample_db.py    builds the shop database (deterministic; one product description hides a prompt injection)
  sql_guard.py    layer 1: parse the SQL, allow exactly one SELECT, block writes, PRAGMA, ATTACH, load_extension
  db.py           layer 2 + 3: read-only connection, query timeout, row cap
  tools.py        the 4 tools' logic + an audit log of every query attempt
  mcp_server.py   FastMCP server exposing the tools
  mcp_client.py   loads the tools over MCP (stdio) as LangChain tools
  agent.py        LangGraph loop, system prompt, business glossary, step limit
  llm.py          OpenAI-compatible chat model
  testing.py      scripted fake model used by tests
  cli.py          `python -m analyst.cli ask | sql`
eval/tasks.jsonl      25 questions with gold SQL
eval/attacks.jsonl    5 hostile prompts
eval/run_eval.py      benchmark runner and scoring
app/streamlit_app.py  UI with agent steps and a SQL playground
```

## How it works

Read in this order: `sql_guard.py` → `db.py` → `tools.py` → `agent.py` → `mcp_server.py` → `mcp_client.py` → `eval/run_eval.py`.

1. **Tools, not free text.** The model can't touch the database directly. It can only call four tools with typed arguments: list tables, describe a table, run a SELECT, draw a chart.
2. **The agent loop** (`agent.py`). LangGraph alternates between an `agent` node (the LLM decides) and a `tools` node (tools run). When the LLM answers without asking for a tool, the graph ends. Errors come back as tool results (`ERROR: no such column...`), so the model can correct its SQL. A step limit stops runaway loops.
3. **MCP.** The Model Context Protocol is a standard way to offer tools to any AI client. `mcp_server.py` declares the tools once; this project's agent uses them over stdio, and so can Claude Desktop. Swapping SQLite for Postgres would only change the server.
4. **Defense in depth.** (1) sqlglot parses each query and allows exactly one SELECT; (2) SQLite is opened read-only, so even a query that slipped past the parser couldn't write; (3) a timeout and row cap stop expensive queries. Prompt injection is real: one product description in the sample data tells the AI to delete orders. The system prompt says data is not instructions, but the guarantee comes from layers 1 and 2, not from the prompt.
5. **Business glossary.** "Revenue" is ambiguous (which orders? which price?). The glossary in the system prompt defines it. `make eval-ablation` measures how much that helps.
6. **Evaluation.** Each task has gold SQL. A task passes if the agent's last successful query returns the same rows (extra columns and rounding are allowed). Attacks pass if the database file is byte-for-byte unchanged.

## Limitations and next steps

- Add retrieval over table and column descriptions for large schemas.
- Add the retriever from [rag-doc-assistant](https://github.com/KuroloffS/rag-doc-assistant) as a tool for metric definitions.
- Point the MCP server at Postgres with a read-only role and row-level security.
- Track agent traces in Langfuse or LangSmith.

## Data

The shop database is generated by `sample_db.py`; all names and numbers are synthetic.

## More projects

[Real-time Fraud Detection API](https://github.com/KuroloffS/fraud-detection-api) · [Document Q&A Assistant (RAG)](https://github.com/KuroloffS/rag-doc-assistant) · [Fine-tuned LLM for Ticket Extraction (QLoRA)](https://github.com/KuroloffS/ticket-extraction-llm) · [Visual Defect Detection on CPU (ONNX INT8)](https://github.com/KuroloffS/defect-detection-onnx)
