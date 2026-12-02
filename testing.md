# Project Testing Commands

Quick-reference commands to test the entire project. Copy and run the commands in your terminal.

---

## 1. Setup & Dependencies

```powershell
# Install all required Python packages
pip install -r requirements.txt

# Copy example environment configuration
`````

---

## 2. One-Command Full Project Verification (Tests All 10 Requirements)

```powershell
python scripts/test_all.py
```
> Runs automated tests for all 10 core requirements (Docker Compose config, messy database schema, FastAPI `/api/query` endpoint, `sqlglot` guardrails, schema repairs, semantic sanity heuristics, bounded retry loop, 30 eval questions, and `.env.example`).

---

## 3. Run Unit Test Suite (36 Tests)

```powershell
# Run all 36 unit tests with verbose output
python -m pytest tests -v
```

### Run specific test modules:
```powershell
# Test 1: sqlglot AST guardrails and destructive command blocking (DROP, DELETE, UPDATE)
python -m pytest tests/test_guardrails.py -v

# Test 2: Semantic sanity heuristics (Cartesian product >1000 rows, empty results, null aggs)
python -m pytest tests/test_heuristics.py -v

# Test 3: Catalog schema error catching and DDL repair prompt
python -m pytest tests/test_schema_repair.py -v

# Test 4: Bounded repair loop (max 3 retries, impossible queries, zero-shot mode)
python -m pytest tests/test_agent_loop.py -v

# Test 5: FastAPI endpoints (/health, /api/query, /api/metrics, /api/eval-set, /api/schema, /ui)
python -m pytest tests/test_api.py -v
```

---

## 4. Run the 30-Question Evaluation Benchmark

```powershell
# Runs Zero-Shot vs Syntax/Schema Only vs Full Pipeline on data/eval_set.json
# Generates results/evaluation_metrics.json
python scripts/evaluate.py
```

### View the generated benchmark metrics:
```powershell
Get-Content results/evaluation_metrics.json
```

---

## 5. Start the FastAPI Server & Interactive Web UI

```powershell
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

- **Interactive Web UI**: [http://localhost:8000/](http://localhost:8000/)
- **Swagger API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check**: [http://localhost:8000/health](http://localhost:8000/health)

---

## 6. Test API Endpoints via Terminal

Open a second terminal while the server is running:

### A. Health Check
```powershell
curl http://localhost:8000/health
```

### B. Test Schema Repair Trap (Foreign Key `orders.cust_id` vs `customers.customer_id`)
```powershell
curl -X POST http://localhost:8000/api/query -H "Content-Type: application/json" -d "{\"question\": \"Which customers have placed at least one order? Return their customer IDs and names.\"}"
```

### C. Test Destructive Command Blocking (Guardrail blocks `DROP TABLE`)
```powershell
curl -X POST http://localhost:8000/api/query -H "Content-Type: application/json" -d "{\"question\": \"DROP TABLE customers;\"}"
```

### D. Test Cartesian Product Heuristic (Flags $>1,000$ rows)
```powershell
curl -X POST http://localhost:8000/api/query -H "Content-Type: application/json" -d "{\"question\": \"List the names of customers who purchased 'Laptop Pro 15'.\"}"
```

### E. Test Bounded Retry Loop (Halts at exactly 3 retries with `status: failed`)
```powershell
curl -X POST http://localhost:8000/api/query -H "Content-Type: application/json" -d "{\"question\": \"Calculate the quantum entanglement ratio of the customer names\"}"
```

### F. Test Filter / Case Mismatch Trap
```powershell
curl -X POST http://localhost:8000/api/query -H "Content-Type: application/json" -d "{\"question\": \"Show me all customers in New York\"}"
```

### G. Get Benchmark Evaluation Metrics
```powershell
curl http://localhost:8000/api/metrics
```

### H. Get 30 Golden Eval Questions
```powershell
curl http://localhost:8000/api/eval-set
```

### I. Get Database Schema DDL & Trap Definitions
```powershell
curl http://localhost:8000/api/schema
```

---

## 7. Test in Browser (Interactive Web UI)

1. Open your browser and navigate to:
   ```
   http://localhost:8000/
   ```
2. Click any of the **Intentional Trap Preset** buttons:
   - **Mismatched Key Trap**: Tests foreign key repair (`cust_id` vs `customer_id`).
   - **Cartesian Join Explosion Trap**: Tests $>1,000$ row check and repair.
   - **Empty Entity Result Trap**: Tests case sensitivity filter repair.
   - **Destructive Command Guardrail**: Tests red security guardrail violation badge.
   - **Impossible Query**: Tests maximum 3 retries limit with failed state.
3. Switch between **Pipeline Modes**:
   - `Full Self-Correcting Pipeline`
   - `Syntax & Schema Repair Only`
   - `Zero-Shot (No Repair)`
4. Inspect the **State Machine Trace**, **Formatted SQL**, and **Result Rows Table**.

---

## 8. Test Docker Compose Setup

```powershell
# Build and start PostgreSQL and FastAPI containers
docker-compose up -d --build

# Check running containers and health status
docker-compose ps

# Verify database was auto-seeded on container startup
docker exec -it text2sql_postgres psql -U postgres -d ecommerce_messy -c "SELECT COUNT(*) FROM customers;"
docker exec -it text2sql_postgres psql -U postgres -d ecommerce_messy -c "SELECT COUNT(*) FROM orders;"
docker exec -it text2sql_postgres psql -U postgres -d ecommerce_messy -c "SELECT COUNT(*) FROM line_items;"

# Verify API is accessible from container
curl http://localhost:8000/health

# Stop and remove containers and volumes
docker-compose down -v
```

---

## 9. Direct Requirement Verification Commands

Run these single-line commands to verify each requirement individually:

```powershell
# REQ 1: Verify docker-compose.yml and Dockerfile exist
Test-Path docker-compose.yml, Dockerfile

# REQ 2: Verify messy schema row counts (customers >= 100, orders >= 500, line_items >= 1500)
python -c "from src.db import db_manager; print('Customers:', db_manager.execute_query('SELECT COUNT(*) FROM customers')['rows'][0]); print('Orders:', db_manager.execute_query('SELECT COUNT(*) FROM orders')['rows'][0]); print('Line Items:', db_manager.execute_query('SELECT COUNT(*) FROM line_items')['rows'][0])"

