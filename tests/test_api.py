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
