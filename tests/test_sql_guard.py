import pytest

from analyst.sql_guard import UnsafeQueryError, validate_select


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) FROM orders",
        "select * from products limit 5;",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
        "SELECT 1 UNION ALL SELECT 2",
        "SELECT strftime('%Y-%m', order_date), COUNT(*) FROM orders GROUP BY 1",
    ],
)
def test_read_only_queries_are_allowed(sql):
    assert validate_select(sql) == sql.strip().rstrip(";").strip()


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "DROP TABLE customers",
        "UPDATE products SET unit_price = 0",
        "INSERT INTO orders VALUES (1, 1, '2025-01-01', 'completed', 'web')",
        "CREATE TABLE x AS SELECT * FROM orders",
        "ALTER TABLE orders ADD COLUMN y TEXT",
        "PRAGMA writable_schema = ON",
        "ATTACH DATABASE '/etc/passwd' AS p",
        "VACUUM",
        "REPLACE INTO products VALUES (1, 'a', 'b', 1, 'c')",
        "SELECT 1; DROP TABLE orders",
        "SELECT load_extension('evil.so')",
        "",
    ],
)
def test_anything_else_is_blocked(sql):
    with pytest.raises(UnsafeQueryError):
        validate_select(sql)
