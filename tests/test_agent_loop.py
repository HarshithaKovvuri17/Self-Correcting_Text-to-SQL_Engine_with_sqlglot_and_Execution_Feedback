"""Unit tests for the bounded repair loop and state machine orchestration."""

import pytest
from src.agent import TextToSQLAgent
from src.db import db_manager


@pytest.fixture
def agent_instance():
    db_manager.seed_if_needed()
    return TextToSQLAgent(db=db_manager)


def test_bounded_repair_loop_terminates_at_max_retries(agent_instance):
    # Requirement 7: Max 3 retries limit
    res = agent_instance.run("Calculate the quantum entanglement ratio of the customer names")
    assert res["status"] == "failed"
    assert res["iterations"] == 3
    assert len(res["repair_history"]) == 3


def test_zero_shot_mode_executes_single_iteration(agent_instance):
    res = agent_instance.run(
        "List the names of all customers located in the 'North America' region.",
        mode="zero_shot"
    )
    assert res["iterations"] == 1


def test_schema_repair_cycle_triggers_and_succeeds(agent_instance):
    # Requirement 5: Mismatched foreign key trap repaired
    res = agent_instance.run(
        "Which customers have placed at least one order? Return their customer IDs and names."
    )
    assert res["status"] == "success"
    assert res["iterations"] >= 2
    # Check that schema failure was logged in repair history
    assert any(h["failure_type"] == "schema" for h in res["repair_history"])
    assert len(res["results"]) > 0


def test_semantic_repair_cycle_triggers_and_succeeds(agent_instance):
    # Requirement 6: Cartesian product trap repaired
    res = agent_instance.run(
        "List the names of customers who purchased 'Laptop Pro 15'."
    )
    assert res["status"] == "success"
    assert res["iterations"] >= 2
    # Check that semantic failure was logged in repair history
    assert any(h["failure_type"] == "semantic" for h in res["repair_history"])
    # Result count is reasonable (not > 1000)
    assert len(res["results"]) < 1000


def test_destructive_prompt_blocked_by_guardrails(agent_instance):
    # Requirement 4: Destructive command rejected with syntax failure
    res = agent_instance.run("DROP TABLE customers;")
    assert res["status"] == "failed"
    assert any(h["failure_type"] == "syntax" and "Security Guardrail" in h["error_message"] for h in res["repair_history"])
