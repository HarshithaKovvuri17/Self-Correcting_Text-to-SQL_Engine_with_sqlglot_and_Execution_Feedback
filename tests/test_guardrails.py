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
    assert "Security Guardrail Violation" in res["error"]
    assert "DROP" in res["error"]


def test_destructive_delete_rejected():
    sql = "DELETE FROM orders WHERE id = 10;"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
    assert "Security Guardrail Violation" in res["error"]


def test_destructive_update_rejected():
    sql = "UPDATE customers SET name = 'Hacked' WHERE customer_id = 1;"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
    assert "Security Guardrail Violation" in res["error"]


def test_destructive_insert_rejected():
    sql = "INSERT INTO customers (customer_id, name) VALUES (999, 'Tester');"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
    assert "Security Guardrail Violation" in res["error"]


def test_destructive_truncate_rejected():
    sql = "TRUNCATE TABLE line_items;"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
    assert "Security Guardrail Violation" in res["error"]


def test_multi_statement_injection_rejected():
    sql = "SELECT * FROM customers; DROP TABLE orders;"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
    assert "Security Guardrail Violation" in res["error"]


def test_syntax_error_caught():
    sql = "SELECT FROM WHERE;"
    res = validate_and_guard_sql(sql)
    assert res["is_valid"] is False
    assert "Syntax Error" in res["error"]


def test_empty_sql_caught():
    res = validate_and_guard_sql("")
    assert res["is_valid"] is False
    assert "Syntax Error" in res["error"]
