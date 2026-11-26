"""Unit tests for database catalog validation and schema repair logic."""

import pytest
from src.db import db_manager
from src.prompts import get_schema_repair_prompt


def test_schema_ddl_contains_intentional_traps():
    ddl = db_manager.get_schema_ddl()
    assert "customers" in ddl
    assert "customer_id" in ddl
    assert "orders" in ddl
    assert "cust_id" in ddl
    assert "line_items" in ddl
    assert "unit_price" in ddl


def test_undefined_column_error_detection():
    db_manager.seed_if_needed()
    # Querying invalid column 'id' on customers
    res = db_manager.execute_query("SELECT id FROM customers LIMIT 1;")
    assert res["success"] is False
    assert res["error_type"] == "schema"
    assert db_manager.is_schema_error(res["error"]) is True

