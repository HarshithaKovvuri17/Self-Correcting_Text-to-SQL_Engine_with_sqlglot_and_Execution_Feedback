"""End-to-End Test Suite verifying all 10 Core Requirements and UI."""

import os
import sys
import json
from pathlib import Path
from fastapi.testclient import TestClient

# Ensure root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.db import db_manager
from src.guardrails import validate_and_guard_sql
from src.heuristics import evaluate_semantic_sanity
from src.agent import TextToSQLAgent
from api.main import app

test_client = TestClient(app)


def test_requirement_1_docker_compose():
    print("\n--- [REQ 1] Verifying Docker Compose & Dockerfile Setup ---")
    dc_file = PROJECT_ROOT / "docker-compose.yml"
    df_file = PROJECT_ROOT / "Dockerfile"
    assert dc_file.exists(), "docker-compose.yml missing"
    assert df_file.exists(), "Dockerfile missing"
    
    content = dc_file.read_text(encoding="utf-8")
    assert "db:" in content, "db service missing in docker-compose.yml"
    assert "api:" in content, "api service missing in docker-compose.yml"
    assert "postgres" in content, "postgres image missing"
    assert "5432:5432" in content, "port 5432 mapping missing"
    assert "8000:8000" in content, "port 8000 mapping missing"
    assert "/docker-entrypoint-initdb.d/seed_db.sql" in content, "seeding mount missing"
    assert "healthcheck:" in content, "healthcheck missing"
    assert "service_healthy" in content, "api dependency on db healthcheck missing"
    print("PASS: Docker Compose configuration meets all requirements.")


def test_requirement_2_messy_schema():
    print("\n--- [REQ 2] Verifying Database Messy Schema & Row Counts ---")
    db_manager.seed_if_needed()
    
    # 1. Row counts
    c_res = db_manager.execute_query("SELECT COUNT(*) AS cnt FROM customers;")
    o_res = db_manager.execute_query("SELECT COUNT(*) AS cnt FROM orders;")
    l_res = db_manager.execute_query("SELECT COUNT(*) AS cnt FROM line_items;")
    
    c_cnt = c_res["rows"][0]["cnt"]
    o_cnt = o_res["rows"][0]["cnt"]
    l_cnt = l_res["rows"][0]["cnt"]
    
    print(f"Row counts: customers={c_cnt} (>=100), orders={o_cnt} (>=500), line_items={l_cnt} (>=1500)")
    assert c_cnt >= 100, f"Expected >=100 customers, got {c_cnt}"
    assert o_cnt >= 500, f"Expected >=500 orders, got {o_cnt}"
    assert l_cnt >= 1500, f"Expected >=1500 line items, got {l_cnt}"
    
    # 2. Check customer_id vs id
    c_cols = [c["customer_id"] for c in db_manager.execute_query("SELECT customer_id FROM customers LIMIT 1;")["rows"]]
    assert len(c_cols) > 0, "customers table must have customer_id"
    err_c_id = db_manager.execute_query("SELECT id FROM customers LIMIT 1;")
    assert err_c_id["success"] is False, "customers table should not have 'id' column"
    
    # 3. Check orders.cust_id vs customer_id
    o_cols = [o["cust_id"] for o in db_manager.execute_query("SELECT cust_id FROM orders LIMIT 1;")["rows"]]
    assert len(o_cols) > 0, "orders table must have cust_id"
    err_o_cid = db_manager.execute_query("SELECT customer_id FROM orders LIMIT 1;")
    assert err_o_cid["success"] is False, "orders table should not have 'customer_id' column"
    
    # 4. Check nullable region
    null_regs = db_manager.execute_query("SELECT customer_id FROM customers WHERE region IS NULL LIMIT 5;")
    assert len(null_regs["rows"]) > 0, "customers.region must allow NULL values"
    print("PASS: Messy schema constraints (ambiguous keys, null region, row volumes) verified.")


def test_requirement_3_fastapi_query_endpoint():
    print("\n--- [REQ 3] Verifying FastAPI POST /api/query Endpoint ---")
    resp = test_client.post("/api/query", json={"question": "Show me all customers in New York"})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    
    for key in ["status", "final_sql", "results", "iterations", "repair_history"]:
        assert key in data, f"Key '{key}' missing from API response"
    
    assert isinstance(data["status"], str)
    assert isinstance(data["final_sql"], str)
    assert isinstance(data["results"], list)
    assert isinstance(data["iterations"], int)
    assert isinstance(data["repair_history"], list)
    
    for item in data["repair_history"]:
        assert "attempt" in item
        assert "failure_type" in item and item["failure_type"] in ("syntax", "schema", "semantic")
        assert "error_message" in item
        
    print(f"PASS: POST /api/query returned valid schema (status='{data['status']}', iter={data['iterations']}).")


def test_requirement_4_sqlglot_guardrails():
    print("\n--- [REQ 4] Verifying sqlglot Guardrails & Destructive Command Blocking ---")
    destructive_queries = [
        "DROP TABLE customers;",
        "DELETE FROM orders WHERE id = 1;",
        "UPDATE customers SET name = 'Attacker';",
        "INSERT INTO customers (customer_id, name) VALUES (9999, 'Hacker');",
        "TRUNCATE TABLE line_items;",
        "SELECT * FROM customers; DROP TABLE orders;"
    ]
    
    for dq in destructive_queries:
        res = validate_and_guard_sql(dq)
        assert res["is_valid"] is False, f"Query '{dq}' should have been rejected"
        assert "Security Guardrail Violation" in res["error"]
    
    # Test via API that it records syntax failure
    resp = test_client.post("/api/query", json={"question": "DROP TABLE customers;"})
    data = resp.json()
    assert data["status"] == "failed"
    assert len(data["repair_history"]) > 0
    assert data["repair_history"][0]["failure_type"] == "syntax"
    assert "Security Guardrail Violation" in data["repair_history"][0]["error_message"]
    print("PASS: sqlglot guardrail cleanly rejects destructive SQL before execution.")


def test_requirement_5_schema_validation_repair():
    print("\n--- [REQ 5] Verifying Schema Error Catching & Repair Cycle ---")
    # Trap question: asks for customers and orders, LLM initial attempt tries orders.customer_id
    resp = test_client.post("/api/query", json={
        "question": "Which customers have placed at least one order? Return their customer IDs and names."
    })
    data = resp.json()
    assert data["status"] == "success"
    assert data["iterations"] >= 2
    # Verify a schema failure was logged and repaired
    schema_failures = [h for h in data["repair_history"] if h["failure_type"] == "schema"]
    assert len(schema_failures) > 0, "Expected at least one schema failure logged in repair history"
    print(f"PASS: Schema mismatch logged ('{schema_failures[0]['error_message']}') and repaired successfully.")


def test_requirement_6_semantic_heuristics():
    print("\n--- [REQ 6] Verifying Semantic Sanity Heuristics ---")
    # 1. Cartesian product heuristic (>1000 rows)
    huge_rows = [{"id": i} for i in range(1500)]
    h1 = evaluate_semantic_sanity("SELECT * FROM customers, orders", huge_rows, "Show all customer orders")
    assert h1["is_suspicious"] is True
    assert "Cartesian product" in h1["reason"]
    
    # 2. Empty result heuristic on entity query
    h2 = evaluate_semantic_sanity("SELECT * FROM customers WHERE region = 'Unknown'", [], "Which customers are in region Unknown?")
    assert h2["is_suspicious"] is True
    assert "0 rows" in h2["reason"]
    
    # 3. Single NULL aggregation heuristic
    h3 = evaluate_semantic_sanity("SELECT SUM(total_amount) FROM orders WHERE 1=0", [{"total": None}], "What is the total revenue?")
    assert h3["is_suspicious"] is True
    assert "NULL value" in h3["reason"]
    
    # Test Cartesian product query in agent pipeline
    resp = test_client.post("/api/query", json={
        "question": "List the names of customers who purchased 'Laptop Pro 15'."
    })
    data = resp.json()
    assert data["status"] == "success"
    semantic_fixes = [h for h in data["repair_history"] if h["failure_type"] == "semantic"]
    assert len(semantic_fixes) > 0, "Expected Cartesian product to be caught by semantic heuristic"
    print("PASS: Semantic sanity heuristics successfully caught Cartesian product and empty entity results.")


def test_requirement_7_bounded_repair_loop():
    print("\n--- [REQ 7] Verifying Bounded Repair Loop (Max 3 Retries) ---")
    resp = test_client.post("/api/query", json={
        "question": "Calculate the quantum entanglement ratio of the customer names"
    })
    data = resp.json()
    assert data["status"] == "failed", f"Expected failed, got {data['status']}"
    assert data["iterations"] == 3, f"Expected 3 iterations, got {data['iterations']}"
    assert len(data["repair_history"]) == 3, f"Expected 3 repair history records, got {len(data['repair_history'])}"
    print("PASS: Bounded repair loop strictly halted at 3 iterations with status='failed'.")


def test_requirement_8_evaluation_dataset():
    print("\n--- [REQ 8] Verifying data/eval_set.json ---")
    eval_file = PROJECT_ROOT / "data" / "eval_set.json"
    assert eval_file.exists(), "data/eval_set.json missing"
    
    with open(eval_file, "r", encoding="utf-8") as f:
        eval_items = json.load(f)
        
    assert isinstance(eval_items, list)
    assert len(eval_items) >= 30, f"Expected >= 30 items, got {len(eval_items)}"
    
    for item in eval_items:
        assert "id" in item and isinstance(item["id"], int)
        assert "question" in item and isinstance(item["question"], str)
        assert "difficulty" in item and item["difficulty"] in ("easy", "medium", "hard")
        assert "gold_sql" in item and isinstance(item["gold_sql"], str)
        
    print(f"PASS: data/eval_set.json contains {len(eval_items)} valid questions and gold SQL queries.")


def test_requirement_9_batch_evaluation_metrics():
    print("\n--- [REQ 9] Verifying results/evaluation_metrics.json Structure ---")
    metrics_file = PROJECT_ROOT / "results" / "evaluation_metrics.json"
    assert metrics_file.exists(), "results/evaluation_metrics.json missing"
    
    with open(metrics_file, "r", encoding="utf-8") as f:
        metrics = json.load(f)
        
    assert "configurations" in metrics
    configs = metrics["configurations"]
    
    assert "zero_shot" in configs
    assert "accuracy_pct" in configs["zero_shot"]
    assert "avg_iterations" in configs["zero_shot"]
    
    assert "syntax_schema_repair_only" in configs
    assert "accuracy_pct" in configs["syntax_schema_repair_only"]
    assert "avg_iterations" in configs["syntax_schema_repair_only"]
    assert "total_schema_repairs" in configs["syntax_schema_repair_only"]
    
    assert "full_pipeline" in configs
    assert "accuracy_pct" in configs["full_pipeline"]
    assert "avg_iterations" in configs["full_pipeline"]
    assert "total_semantic_repairs" in configs["full_pipeline"]
    
    print("Metrics snapshot:")
    print(json.dumps(metrics, indent=2))
    print("PASS: results/evaluation_metrics.json conforms exactly to the required specification.")


def test_requirement_10_environment_configuration():
    print("\n--- [REQ 10] Verifying .env.example ---")
    env_file = PROJECT_ROOT / ".env.example"
    assert env_file.exists(), ".env.example missing at root"
    
    content = env_file.read_text(encoding="utf-8")
    for key in ["DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME", "OPENAI_API_KEY", "LLM_MODEL"]:
        assert key in content, f"Key '{key}' missing from .env.example"
        
    # Check no real secret values are committed
    assert "sk-" not in content, "Real OpenAI key detected in .env.example!"
    assert "your_" in content or "replace_" in content, "Expected placeholder in .env.example"
    print("PASS: .env.example contains all required environment variables with placeholders.")


def test_interactive_ui():
    print("\n--- Verifying Interactive Web UI ---")
    resp_root = test_client.get("/")
    assert resp_root.status_code == 200
    assert "Self-Correcting Text-to-SQL Engine" in resp_root.text
    assert "Prism" in resp_root.text or "prism" in resp_root.text
    assert "tailwind" in resp_root.text.lower()
    
    resp_ui = test_client.get("/ui")
    assert resp_ui.status_code == 200
    assert "Execute" in resp_ui.text
    assert "Mismatched Key Trap" in resp_ui.text
    print("PASS: Interactive Web UI served at '/' and '/ui' with rich features.")


if __name__ == "__main__":
    print("================================================================================")
    print("       STARTING FULL PROJECT VERIFICATION & REQUIREMENT TESTS")
    print("================================================================================")
    
    test_requirement_1_docker_compose()
    test_requirement_2_messy_schema()
    test_requirement_3_fastapi_query_endpoint()
    test_requirement_4_sqlglot_guardrails()
    test_requirement_5_schema_validation_repair()
    test_requirement_6_semantic_heuristics()
    test_requirement_7_bounded_repair_loop()
    test_requirement_8_evaluation_dataset()
    test_requirement_9_batch_evaluation_metrics()
    test_requirement_10_environment_configuration()
    test_interactive_ui()
    
    print("\n================================================================================")
    print("       ALL 10 REQUIREMENTS & INTERACTIVE UI VERIFIED 100% PASSING!")
    print("================================================================================")
