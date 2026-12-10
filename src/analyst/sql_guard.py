"""SQL guard: only a single read-only SELECT may run.

This is the first of three layers of protection:
  1. this parser-based check (rejects anything that is not one SELECT),
  2. the database is opened read-only (sqlite `mode=ro` + `PRAGMA query_only`),
  3. row limits and a timeout (see db.py).
Even if the LLM is tricked by a prompt injection, a write can't get through.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

FORBIDDEN_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Command,
    exp.Pragma,
    exp.Attach,
    exp.Detach,
    exp.Transaction,
    exp.Commit,
    exp.Merge,
    exp.Set,
    exp.Use,
    exp.Copy,
)
FORBIDDEN_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}


class UnsafeQueryError(ValueError):
    """The query is not a single read-only SELECT."""


def validate_select(sql: str) -> str:
    """Return the query (without trailing semicolons) if it is one read-only SELECT, else raise."""
    query = sql.strip().rstrip(";").strip()
    if not query:
        raise UnsafeQueryError("The query is empty")
    try:
        statements = [s for s in sqlglot.parse(query, read="sqlite") if s is not None]
    except ParseError as error:
        raise UnsafeQueryError(f"Could not parse the query: {str(error).splitlines()[0]}") from error

    if len(statements) != 1:
        raise UnsafeQueryError("Exactly one statement is allowed")
    statement = statements[0]
    if not isinstance(statement, exp.Query):
        raise UnsafeQueryError(f"Only SELECT queries are allowed, got {statement.key.upper()}")
    for node in statement.walk():
        if isinstance(node, FORBIDDEN_NODES):
            raise UnsafeQueryError(f"{node.key.upper()} is not allowed inside a query")
        if isinstance(node, exp.Anonymous) and node.name.lower() in FORBIDDEN_FUNCTIONS:
            raise UnsafeQueryError(f"Function {node.name} is not allowed")
    return query
