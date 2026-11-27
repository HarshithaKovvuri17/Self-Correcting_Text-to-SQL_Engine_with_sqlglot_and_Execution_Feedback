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


