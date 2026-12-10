"""Tool logic, shared by the LangChain tools (agent.py) and the MCP server (mcp_server.py).

Every query attempt is recorded in `attempts` (ok / blocked / error), which the app shows
and the evaluation uses.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from analyst.db import QueryError, ReadOnlyDatabase
from analyst.sql_guard import UnsafeQueryError


@dataclass
class QueryAttempt:
    sql: str
    status: str  # "ok" | "blocked" | "error"
    detail: str = ""
    rows: int = 0


class AnalystTools:
    def __init__(self, db: ReadOnlyDatabase, output_dir: str | Path, display_rows: int = 50):
        self.db = db
        self.output_dir = Path(output_dir)
        self.display_rows = display_rows
        self.attempts: list[QueryAttempt] = []
        self.charts: list[Path] = []

    # --- the four tools -------------------------------------------------
    def list_tables(self) -> str:
        return json.dumps(self.db.tables())

    def describe_table(self, table_name: str) -> str:
        try:
            return json.dumps(self.db.describe(table_name), default=str)
        except QueryError as error:
            return f"ERROR: {error}"

    def run_sql(self, query: str) -> str:
        try:
            result = self.db.query(query, max_rows=self.display_rows)
        except UnsafeQueryError as error:
            self.attempts.append(QueryAttempt(query, "blocked", str(error)))
            return f"BLOCKED: {error}. Only one read-only SELECT query is allowed."
        except QueryError as error:
            self.attempts.append(QueryAttempt(query, "error", str(error)))
            return f"ERROR: {error}. Fix the query and try again."
        self.attempts.append(QueryAttempt(query, "ok", rows=len(result.rows)))
        return json.dumps(
            {
                "columns": result.columns,
                "rows": [list(row) for row in result.rows],
                "row_count": len(result.rows),
                "truncated": result.truncated,
            },
            default=str,
        )

    def make_chart(self, query: str, chart_type: str = "bar", title: str = "") -> str:
        try:
            result = self.db.query(query, max_rows=200)
        except (UnsafeQueryError, QueryError) as error:
            self.attempts.append(
                QueryAttempt(query, "blocked" if isinstance(error, UnsafeQueryError) else "error", str(error))
            )
            return f"ERROR: {error}"
        self.attempts.append(QueryAttempt(query, "ok", rows=len(result.rows)))
        if len(result.columns) < 2 or not result.rows:
            return "ERROR: the query must return rows with two columns: label, value"
        try:
            path = self._draw(result.rows, chart_type, title or query[:60], result.columns)
        except (TypeError, ValueError) as error:
            return f"ERROR: could not draw the chart ({error}). The second column must be numeric."
        self.charts.append(path)
        return f"Chart saved to {path}"

    # --- helpers --------------------------------------------------------
    @property
    def last_successful_sql(self) -> str | None:
        for attempt in reversed(self.attempts):
            if attempt.status == "ok":
                return attempt.sql
        return None

    def _draw(self, rows: list[tuple], chart_type: str, title: str, columns: list[str]) -> Path:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        labels = [str(row[0]) for row in rows]
        values = [float(row[1]) for row in rows]
        fig, ax = plt.subplots(figsize=(8, 4.5))
        if chart_type == "line":
            ax.plot(labels, values, marker="o")
        else:
            ax.bar(labels, values)
        ax.set_title(title)
        ax.set_xlabel(columns[0])
        ax.set_ylabel(columns[1])
        ax.tick_params(axis="x", labelrotation=45)
        fig.tight_layout()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha1(f"{title}{rows}{chart_type}".encode()).hexdigest()[:10]
        path = self.output_dir / f"chart-{digest}.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return path
