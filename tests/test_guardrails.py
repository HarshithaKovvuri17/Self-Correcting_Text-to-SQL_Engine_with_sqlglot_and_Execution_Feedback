"""Unit tests for AST Guardrails and sqlglot parsing logic."""

import pytest
from src.guardrails import validate_and_guard_sql, clean_sql_input


def test_valid_select_query():
    sql = "SELECT customer_id, name FROM customers WHERE region = 'North America';"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is True
    assert res["error"] is None
    assert "SELECT" in res["sql"].upper()


def test_valid_cte_query():
    sql = """
    WITH high_orders AS (
        SELECT cust_id, total_amount FROM orders WHERE total_amount > 500
    )
    SELECT * FROM high_orders;
    """
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is True
    assert res["error"] is None


def test_valid_set_operations():
    sql = """
    SELECT customer_id FROM customers WHERE region = 'Europe'
    UNION
    SELECT customer_id FROM customers WHERE region = 'APAC';
    """
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is True
    assert res["error"] is None


def test_markdown_code_fence_stripping():
    sql = "```sql\nSELECT customer_id FROM customers;\n```"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is True
    assert res["error"] is None
    assert "```" not in res["sql"]


def test_destructive_drop_table_rejected():
    sql = "DROP TABLE customers;"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
