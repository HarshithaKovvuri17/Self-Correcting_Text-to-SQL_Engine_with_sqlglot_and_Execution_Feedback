"""FastAPI application serving the Text-to-SQL engine with interactive UI."""

import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Ensure root directory is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.db import db_manager
from src.agent import TextToSQLAgent
from src.guardrails import validate_and_guard_sql

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure database is seeded on startup."""
    db_manager.seed_if_needed()
    yield

app = FastAPI(
    title="Self-Correcting Text-to-SQL Engine",
    description="Text-to-SQL agent with sqlglot AST guardrails, catalog validation, and semantic sanity heuristics.",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = TextToSQLAgent(db=db_manager)


# -----------------------------------------------------------------------------
# Request & Response Schemas
# -----------------------------------------------------------------------------
class QueryRequest(BaseModel):
    question: str = Field(..., description="Natural language question to translate into SQL")
    mode: Optional[str] = Field("full_pipeline", description="Pipeline mode: 'full_pipeline', 'syntax_schema_only', 'zero_shot'")


class RepairHistoryItem(BaseModel):
    attempt: int
    failure_type: str  # 'syntax', 'schema', or 'semantic'
    error_message: str


class QueryResponse(BaseModel):
    status: str  # 'success' or 'failed'
    final_sql: str
    results: List[Dict[str, Any]]
    iterations: int
    repair_history: List[RepairHistoryItem]


# -----------------------------------------------------------------------------
# API Endpoints
# -----------------------------------------------------------------------------


@app.get("/health", tags=["System"])
def health_check():
    """Healthcheck endpoint reporting system and database status."""
    c_check = db_manager.execute_query("SELECT COUNT(*) AS cnt FROM customers;")
    is_healthy = c_check["success"]
    return {
        "status": "healthy" if is_healthy else "degraded",
        "database": {
            "engine": "sqlite" if db_manager.use_sqlite else "postgresql",
            "connected": is_healthy,
            "customers_count": c_check["rows"][0]["cnt"] if is_healthy else 0
        }
    }


@app.post("/api/query", response_model=QueryResponse, tags=["Query"])
def query_endpoint(payload: QueryRequest):
    """
    Core Query Endpoint.
    Translates natural language questions to SQL, executing a typed repair loop
    distinguishing Syntax, Schema, and Semantic failures with maximum 3 retries.
    """
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    mode = payload.mode or "full_pipeline"
    if mode not in ("full_pipeline", "syntax_schema_only", "zero_shot"):
        mode = "full_pipeline"

    result = agent.run(question=payload.question, mode=mode)
    return result


@app.get("/api/metrics", tags=["Evaluation"])
def get_metrics():
    """Returns the latest evaluation benchmark metrics."""
    metrics_file = PROJECT_ROOT / "results" / "evaluation_metrics.json"
    if not metrics_file.exists():
        return {
            "message": "Evaluation metrics not yet generated. Run scripts/evaluate.py or POST /api/evaluate"
        }
    with open(metrics_file, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/eval-set", tags=["Evaluation"])
def get_eval_set():
    """Returns the 30 test questions from data/eval_set.json."""
    eval_file = PROJECT_ROOT / "data" / "eval_set.json"
    if not eval_file.exists():
        raise HTTPException(status_code=404, detail="Evaluation dataset not found.")
    with open(eval_file, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/schema", tags=["Database"])
def get_schema():
    """Returns the database schema catalog and messy constraints documentation."""
    return {
        "schema_ddl": db_manager.get_schema_ddl(),
        "intentional_traps": [
            {
                "trap": "Ambiguous Keys",
                "description": "customers table uses 'customer_id' as PK, while orders table uses 'cust_id' as FK."
            },
            {
                "trap": "Denormalization",
                "description": "orders table contains 'total_amount', but line_items contains 'qty' and 'unit_price'."
            },
            {
                "trap": "Nullable Columns",
                "description": "customers.region is nullable. Traps naive WHERE region != 'X' without NULL handling."
            },
            {
                "trap": "Cartesian Product Risk",
                "description": "Querying customer items without joining through orders triggers row count explosion > 1000 rows."
            }
        ]
    }


# -----------------------------------------------------------------------------
# Interactive Web UI (HTML5 + Tailwind CSS + Interactive Trace)
# -----------------------------------------------------------------------------
HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Self-Correcting Text-to-SQL Engine</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/themes/prism-tomorrow.min.css">
  <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/prism.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/prism/1.29.0/components/prism-sql.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@300;400;500;600;700&display=swap');
