"""Unit tests for semantic sanity heuristics."""

import pytest
from src.heuristics import evaluate_semantic_sanity, is_entity_expecting_question, is_aggregation_query


def test_cartesian_product_heuristic_triggers():
    # > 1000 rows indicates Cartesian product explosion
    rows = [{"id": i, "name": f"Item {i}"} for i in range(1200)]
    res = evaluate_semantic_sanity(
        sql="SELECT * FROM customers, line_items",
        results=rows,
        question="Show customer items"
    )
    assert res["is_suspicious"] is True
    assert "Cartesian product" in res["reason"]
    assert "1200 rows" in res["reason"]


def test_cartesian_product_under_threshold_passes():
    rows = [{"id": i, "name": f"Item {i}"} for i in range(250)]
    res = evaluate_semantic_sanity(
        sql="SELECT * FROM customers",
        results=rows,
        question="Show customers"
    )
    assert res["is_suspicious"] is False
    assert res["reason"] is None


def test_empty_results_on_entity_query_triggers():
    res = evaluate_semantic_sanity(
        sql="SELECT * FROM customers WHERE region = 'NonExistent'",
        results=[],
        question="Which customers are located in Atlantis?"
    )
    assert res["is_suspicious"] is True
    assert "returned 0 rows" in res["reason"]


