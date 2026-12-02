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

