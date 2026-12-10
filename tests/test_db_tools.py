import json
import sqlite3

import pytest

from analyst.db import QueryError, ReadOnlyDatabase


def test_tables_and_describe(db):
    tables = {t["table"]: t["rows"] for t in db.tables()}
    assert set(tables) == {"customers", "products", "orders", "order_items"}
    assert tables["customers"] == 400
    description = db.describe("order_items")
    assert {c["name"] for c in description["columns"]} >= {"quantity", "unit_price", "discount"}
    assert {"column": "order_id", "references": "orders.order_id"} in description["foreign_keys"]


def test_describe_rejects_unknown_table(db):
    with pytest.raises(QueryError, match="Unknown table"):
        db.describe("orders; DROP TABLE orders")


def test_database_is_read_only_even_without_the_guard(db):
    con = db._connect()
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM orders")
    con.close()


def test_runaway_query_is_stopped(db_path):
    slow_db = ReadOnlyDatabase(db_path, timeout_s=0.2)
    endless = "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT COUNT(*) FROM n"
    with pytest.raises(QueryError, match="stopped"):
        slow_db.query(endless)


def test_row_limit(db_path):
    result = ReadOnlyDatabase(db_path, max_rows=10).query("SELECT * FROM orders")
    assert len(result.rows) == 10 and result.truncated


def test_run_sql_tool_returns_json_and_records_attempts(core):
    payload = json.loads(core.run_sql("SELECT status, COUNT(*) AS n FROM orders GROUP BY status"))
    assert payload["columns"] == ["status", "n"]
    assert payload["row_count"] == 4
    assert core.run_sql("DROP TABLE orders").startswith("BLOCKED")
    assert core.run_sql("SELECT nope FROM orders").startswith("ERROR")
    assert [a.status for a in core.attempts] == ["ok", "blocked", "error"]
    assert core.last_successful_sql.startswith("SELECT status")


def test_make_chart_saves_png(core):
    message = core.make_chart("SELECT category, COUNT(*) FROM products GROUP BY category", title="Products")
    assert message.startswith("Chart saved to")
    assert core.charts[0].exists() and core.charts[0].stat().st_size > 1000
