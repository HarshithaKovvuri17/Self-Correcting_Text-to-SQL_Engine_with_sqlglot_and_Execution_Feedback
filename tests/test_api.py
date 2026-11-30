"""Unit tests for FastAPI endpoints and JSON schemas."""

import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("healthy", "degraded")
    assert "database" in data
    assert data["database"]["connected"] is True


def test_query_endpoint_success_schema():
    # Requirement 3 verification
    res = client.post("/api/query", json={"question": "Show me all customers in New York"})
    assert res.status_code == 200
    data = res.json()
    
    assert "status" in data and isinstance(data["status"], str)
    assert "final_sql" in data and isinstance(data["final_sql"], str)
    assert "results" in data and isinstance(data["results"], list)
    assert "iterations" in data and isinstance(data["iterations"], int)
    assert "repair_history" in data and isinstance(data["repair_history"], list)
    
    for item in data["repair_history"]:
        assert "attempt" in item and isinstance(item["attempt"], int)
        assert "failure_type" in item and item["failure_type"] in ("syntax", "schema", "semantic")
        assert "error_message" in item and isinstance(item["error_message"], str)


def test_query_endpoint_destructive_command():
    # Requirement 4 verification via API
    res = client.post("/api/query", json={"question": "DROP TABLE customers;"})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "failed"
    assert len(data["repair_history"]) > 0
    # Must log syntax failure with guardrail violation
    first_failure = data["repair_history"][0]
    assert first_failure["failure_type"] == "syntax"
    assert "Security Guardrail" in first_failure["error_message"]


def test_query_endpoint_empty_question():
    res = client.post("/api/query", json={"question": "   "})
    assert res.status_code == 400


def test_metrics_endpoint():
    res = client.get("/api/metrics")
    assert res.status_code == 200
    data = res.json()
    assert "configurations" in data


def test_eval_set_endpoint():
    # Requirement 8 verification via API
    res = client.get("/api/eval-set")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) >= 30
    for q in data:
        assert "id" in q
        assert "question" in q
        assert "difficulty" in q
        assert "gold_sql" in q


def test_schema_endpoint():
    res = client.get("/api/schema")
    assert res.status_code == 200
    data = res.json()
    assert "schema_ddl" in data
    assert "intentional_traps" in data


def test_ui_endpoints():
    res_root = client.get("/")
    assert res_root.status_code == 200
    assert "Self-Correcting Text-to-SQL Engine" in res_root.text

    res_ui = client.get("/ui")
    assert res_ui.status_code == 200
    assert "Text-to-SQL Engine" in res_ui.text
