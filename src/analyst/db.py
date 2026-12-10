"""Read-only access to the SQLite database, with row limits and a query timeout."""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from analyst.sql_guard import validate_select


class QueryError(RuntimeError):
    """SQLite rejected the query (syntax error, unknown column, timeout...)."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool
    elapsed_ms: float


class ReadOnlyDatabase:
    def __init__(self, path: str | Path, max_rows: int = 10_000, timeout_s: float = 5.0):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"{self.path} not found. Create it with `make db`.")
        self.max_rows = max_rows
        self.timeout_s = timeout_s

    def _connect(self) -> sqlite3.Connection:
        # mode=ro: SQLite itself refuses writes. query_only: a second switch inside SQLite.
        con = sqlite3.connect(f"file:{self.path.resolve()}?mode=ro", uri=True, check_same_thread=False)
        con.execute("PRAGMA query_only = ON")
        return con

    def table_names(self) -> list[str]:
        with closing(self._connect()) as con:
            rows = con.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        return [name for (name,) in rows]

    def tables(self) -> list[dict]:
        with closing(self._connect()) as con:
            return [
                {"table": name, "rows": con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]}
                for name in self.table_names()
            ]

    def describe(self, table: str) -> dict:
        if table not in self.table_names():  # also stops SQL injection through the table name
            raise QueryError(f"Unknown table {table!r}. Tables: {', '.join(self.table_names())}")
        with closing(self._connect()) as con:
            columns = [
                {"name": row[1], "type": row[2], "primary_key": bool(row[5])}
                for row in con.execute(f'PRAGMA table_info("{table}")')
            ]
            foreign_keys = [
                {"column": row[3], "references": f"{row[2]}.{row[4]}"}
                for row in con.execute(f'PRAGMA foreign_key_list("{table}")')
            ]
            cursor = con.execute(f'SELECT * FROM "{table}" LIMIT 3')
            names = [d[0] for d in cursor.description]
            examples = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
        return {"table": table, "columns": columns, "foreign_keys": foreign_keys, "example_rows": examples}

    def query(self, sql: str, max_rows: int | None = None) -> QueryResult:
        query = validate_select(sql)  # raises UnsafeQueryError
        limit = min(max_rows or self.max_rows, self.max_rows)
        deadline = time.monotonic() + self.timeout_s
        started = time.perf_counter()
        con = self._connect()
        # SQLite calls this every 10k VM steps; returning 1 aborts a runaway query
        con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
        try:
            cursor = con.execute(query)
            columns = [d[0] for d in cursor.description or []]
            rows = cursor.fetchmany(limit + 1)
        except sqlite3.OperationalError as error:
            if "interrupted" in str(error):
                raise QueryError(f"Query took longer than {self.timeout_s:.0f}s and was stopped") from error
            raise QueryError(str(error)) from error
        except sqlite3.Error as error:
            raise QueryError(str(error)) from error
        finally:
            con.close()
        return QueryResult(
            columns=columns,
            rows=[tuple(r) for r in rows[:limit]],
            truncated=len(rows) > limit,
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
        )
