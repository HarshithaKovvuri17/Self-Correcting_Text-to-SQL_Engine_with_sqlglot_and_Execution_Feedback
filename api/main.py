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
    body { font-family: 'Inter', sans-serif; }
    code, pre { font-family: 'JetBrains Mono', monospace; }
    .neon-border { box-shadow: 0 0 15px rgba(59, 130, 246, 0.2); }
  </style>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col">

  <!-- Top Navbar -->
  <header class="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-50">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center shadow-lg shadow-blue-500/30">
          <i class="fa-solid fa-database text-white text-lg"></i>
        </div>
        <div>
          <h1 class="text-lg font-bold text-white tracking-tight flex items-center gap-2">
            Text-to-SQL Engine
            <span class="text-xs font-semibold px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30">Typed Self-Correction</span>
          </h1>
          <p class="text-xs text-slate-400">sqlglot AST Guardrails • Execution Feedback • Semantic Heuristics</p>
        </div>
      </div>
      <div class="flex items-center space-x-3">
        <div id="healthBadge" class="flex items-center space-x-2 px-3 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
          <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
          <span id="healthText">Database Connected</span>
        </div>
        <a href="/docs" target="_blank" class="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition">
          <i class="fa-solid fa-code mr-1"></i> API Docs
        </a>
      </div>
    </div>
  </header>

  <!-- Main Container -->
  <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex-1 w-full space-y-6">

    <!-- Architecture & State Machine Flow Header -->
    <div class="p-4 rounded-xl bg-slate-900 border border-slate-800 shadow-md">
      <div class="flex flex-wrap items-center justify-between gap-4 text-xs font-medium text-slate-400">
        <div class="flex items-center gap-2">
          <span class="w-6 h-6 rounded-full bg-blue-500/20 text-blue-400 flex items-center justify-center font-bold">1</span>
          <span>NL Question</span>
        </div>
        <i class="fa-solid fa-arrow-right text-slate-600"></i>
        <div class="flex items-center gap-2">
          <span class="w-6 h-6 rounded-full bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold">2</span>
          <span>sqlglot AST & Guardrails</span>
        </div>
        <i class="fa-solid fa-arrow-right text-slate-600"></i>
        <div class="flex items-center gap-2">
          <span class="w-6 h-6 rounded-full bg-purple-500/20 text-purple-400 flex items-center justify-center font-bold">3</span>
          <span>Catalog & DB Execution</span>
        </div>
        <i class="fa-solid fa-arrow-right text-slate-600"></i>
        <div class="flex items-center gap-2">
          <span class="w-6 h-6 rounded-full bg-cyan-500/20 text-cyan-400 flex items-center justify-center font-bold">4</span>
          <span>Semantic Heuristics</span>
        </div>
        <i class="fa-solid fa-arrow-right text-slate-600"></i>
        <div class="flex items-center gap-2">
          <span class="w-6 h-6 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center font-bold">5</span>
          <span>Sanity-Checked Data</span>
        </div>
      </div>
    </div>

    <!-- Query Input & Preset Console -->
    <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-xl space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <label class="text-sm font-semibold text-slate-200 flex items-center gap-2">
          <i class="fa-solid fa-comment-dots text-blue-400"></i> Ask a Natural Language Question
        </label>
        <div class="flex items-center space-x-2">
          <span class="text-xs text-slate-400 font-medium">Pipeline Mode:</span>
          <select id="modeSelect" class="bg-slate-800 border border-slate-700 text-xs rounded-lg px-3 py-1.5 text-slate-200 focus:ring-2 focus:ring-blue-500 focus:outline-none">
            <option value="full_pipeline" selected>Full Self-Correcting Pipeline (Recommended)</option>
            <option value="syntax_schema_only">Syntax & Schema Repair Only</option>
            <option value="zero_shot">Zero-Shot (No Repair)</option>
          </select>
        </div>
      </div>

      <!-- Input and Run Button -->
      <div class="flex gap-2">
        <div class="relative flex-1">
          <input id="questionInput" type="text"
            placeholder="e.g. Which customers have placed at least one order? Return their customer IDs and names."
            class="w-full bg-slate-950 border border-slate-700 rounded-xl px-4 py-3.5 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition"
            value="Which customers have placed at least one order? Return their customer IDs and names."
          />
        </div>
        <button id="runBtn" onclick="submitQuery()" class="px-6 py-3.5 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-medium text-sm rounded-xl flex items-center gap-2 shadow-lg shadow-blue-600/30 transition transform active:scale-95">
          <i class="fa-solid fa-play text-xs"></i>
          <span>Execute</span>
        </button>
      </div>

      <!-- Presets & Traps Quick-Select -->
      <div>
        <p class="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Intentional Schema & Logic Trap Presets:</p>
        <div class="flex flex-wrap gap-2 text-xs">
          <button onclick="setQuery(this)" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition" data-q="Which customers have placed at least one order? Return their customer IDs and names.">
            <i class="fa-solid fa-key text-purple-400 mr-1"></i> Mismatched Key Trap (cust_id vs customer_id)
          </button>
          <button onclick="setQuery(this)" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition" data-q="List the names of customers who purchased 'Laptop Pro 15'.">
            <i class="fa-solid fa-bomb text-cyan-400 mr-1"></i> Cartesian Join Explosion Trap (>1000 rows)
          </button>
          <button onclick="setQuery(this)" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition" data-q="Show me all customers in New York">
            <i class="fa-solid fa-filter text-amber-400 mr-1"></i> Empty Entity Result Trap (Case Filter)
          </button>
          <button onclick="setQuery(this)" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition" data-q="What is the total revenue across all completed orders?">
            <i class="fa-solid fa-calculator text-blue-400 mr-1"></i> Denormalized Total Revenue
          </button>
          <button onclick="setQuery(this)" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition" data-q="DROP TABLE customers;">
            <i class="fa-solid fa-shield-halved text-rose-400 mr-1"></i> Destructive Command Guardrail (DROP)
          </button>
          <button onclick="setQuery(this)" class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition" data-q="Calculate the quantum entanglement ratio of the customer names">
            <i class="fa-solid fa-ban text-slate-400 mr-1"></i> Impossible Query (Max 3 Retries Exhausted)
          </button>
        </div>
      </div>
    </div>

    <!-- Query Results & Repair Trace Section -->
    <div id="resultsSection" class="hidden space-y-6">

      <!-- Status Header Card -->
      <div id="statusCard" class="p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div class="flex items-center space-x-3">
          <div id="statusIcon" class="w-10 h-10 rounded-xl flex items-center justify-center text-lg"></div>
          <div>
            <h2 id="statusTitle" class="text-base font-bold"></h2>
            <p id="statusSubtitle" class="text-xs text-slate-400"></p>
          </div>
        </div>
        <div class="flex items-center gap-3 text-xs">
          <div class="px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700">
            <span class="text-slate-400">Attempts:</span>
            <span id="iterBadge" class="font-bold text-white ml-1"></span>
          </div>
          <div class="px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700">
            <span class="text-slate-400">Rows:</span>
            <span id="rowsBadge" class="font-bold text-white ml-1"></span>
          </div>
        </div>
      </div>

      <!-- Repair Iteration History (if any) -->
      <div id="repairHistoryContainer" class="hidden space-y-3">
        <h3 class="text-sm font-bold text-slate-300 flex items-center gap-2">
          <i class="fa-solid fa-wrench text-amber-400"></i> Self-Correction History & Typed Repairs
        </h3>
        <div id="repairHistoryList" class="space-y-3"></div>
      </div>

      <!-- Final Executed SQL -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden shadow-lg">
        <div class="px-5 py-3 bg-slate-800/60 border-b border-slate-800 flex items-center justify-between">
          <div class="flex items-center space-x-2 text-xs font-semibold text-slate-300">
            <i class="fa-solid fa-terminal text-blue-400"></i>
            <span>Final Executed SQL</span>
          </div>
          <button onclick="copySql()" class="text-xs text-slate-400 hover:text-white flex items-center gap-1 transition">
            <i class="fa-regular fa-copy"></i>
            <span id="copyText">Copy SQL</span>
          </button>
        </div>
        <div class="p-4 bg-slate-950 overflow-x-auto">
          <pre class="text-xs leading-relaxed"><code id="sqlCodeBlock" class="language-sql"></code></pre>
        </div>
      </div>

      <!-- Data Results Table -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden shadow-lg">
        <div class="px-5 py-3 bg-slate-800/60 border-b border-slate-800 flex items-center justify-between">
          <div class="flex items-center space-x-2 text-xs font-semibold text-slate-300">
            <i class="fa-solid fa-table-cells text-emerald-400"></i>
            <span>Execution Result Set</span>
          </div>
          <span id="tableSummary" class="text-xs text-slate-400"></span>
        </div>
        <div class="overflow-x-auto max-h-96">
          <table id="resultsTable" class="w-full text-left text-xs border-collapse">
            <thead id="tableHead" class="bg-slate-950 text-slate-400 sticky top-0 border-b border-slate-800"></thead>
            <tbody id="tableBody" class="divide-y divide-slate-800 text-slate-200"></tbody>
          </table>
        </div>
      </div>

    </div>

    <!-- Benchmarks & Schema Tabs Section -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 pt-4">

      <!-- Benchmark Metrics Card -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-xl space-y-4">
        <div class="flex items-center justify-between">
          <h3 class="text-sm font-bold text-slate-200 flex items-center gap-2">
            <i class="fa-solid fa-chart-column text-indigo-400"></i> Benchmark Evaluation Metrics
          </h3>
          <span class="text-xs text-slate-400">30 Golden Questions</span>
        </div>
        <div id="metricsContent" class="space-y-3">
          <div class="animate-pulse flex space-x-4">
            <div class="flex-1 space-y-2 py-1">
              <div class="h-4 bg-slate-800 rounded"></div>
              <div class="h-4 bg-slate-800 rounded w-5/6"></div>
            </div>
          </div>
        </div>
      </div>

      <!-- Messy Schema Catalog & Traps Card -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-xl space-y-4">
        <div class="flex items-center justify-between">
          <h3 class="text-sm font-bold text-slate-200 flex items-center gap-2">
            <i class="fa-solid fa-layer-group text-purple-400"></i> Intentional Schema Traps
          </h3>
          <span class="text-xs text-purple-400 font-semibold bg-purple-500/10 px-2 py-0.5 rounded border border-purple-500/20">Active Database</span>
        </div>
        <div class="space-y-3 text-xs text-slate-300">
          <div class="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <span class="font-semibold text-purple-300 block mb-1">1. Ambiguous Foreign Key:</span>
            <code class="text-slate-400">customers.customer_id</code> (PK) vs <code class="text-slate-400">orders.cust_id</code> (FK). Traps models assuming <code class="text-slate-400">orders.customer_id</code>.
          </div>
          <div class="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <span class="font-semibold text-purple-300 block mb-1">2. Denormalized Revenue:</span>
            <code class="text-slate-400">orders.total_amount</code> is stored directly, while <code class="text-slate-400">line_items</code> contains <code class="text-slate-400">qty</code> & <code class="text-slate-400">unit_price</code>.
          </div>
          <div class="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <span class="font-semibold text-purple-300 block mb-1">3. Nullable Region:</span>
            <code class="text-slate-400">customers.region</code> allows NULLs. Traps naive string comparisons.
          </div>
          <div class="p-3 rounded-xl bg-slate-950 border border-slate-800">
            <span class="font-semibold text-purple-300 block mb-1">4. Cartesian Explosion (>1000 Rows):</span>
            Joining <code class="text-slate-400">customers</code> directly to <code class="text-slate-400">line_items</code> creates >16,000 rows. Trapped by semantic heuristic.
          </div>
        </div>
      </div>

    </div>

  </main>

  <!-- Footer -->
  <footer class="border-t border-slate-800 py-6 bg-slate-900/50 mt-12 text-center text-xs text-slate-500">
    Built for Self-Correcting Text-to-SQL Engine with sqlglot and Execution Feedback.
  </footer>

  <script>
    function setQuery(btn) {
      document.getElementById('questionInput').value = btn.getAttribute('data-q');
      submitQuery();
    }

    async function submitQuery() {
      const q = document.getElementById('questionInput').value.trim();
      const mode = document.getElementById('modeSelect').value;
      if (!q) return;

      const runBtn = document.getElementById('runBtn');
      runBtn.disabled = true;
      runBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin text-xs"></i><span>Running...</span>';

      try {
        const res = await fetch('/api/query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q, mode: mode })
        });
        const data = await res.json();
        renderResults(data);
      } catch (err) {
        alert('Query failed: ' + err.message);
      } finally {
        runBtn.disabled = false;
        runBtn.innerHTML = '<i class="fa-solid fa-play text-xs"></i><span>Execute</span>';
      }
    }

    function renderResults(data) {
      document.getElementById('resultsSection').classList.remove('hidden');

      // Status card
      const statusCard = document.getElementById('statusCard');
      const statusIcon = document.getElementById('statusIcon');
      const statusTitle = document.getElementById('statusTitle');
      const statusSubtitle = document.getElementById('statusSubtitle');

      if (data.status === 'success') {
        statusCard.className = 'p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-emerald-950/20 border-emerald-500/30 text-emerald-300';
        statusIcon.className = 'w-10 h-10 rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center text-lg';
        statusIcon.innerHTML = '<i class="fa-solid fa-circle-check"></i>';
        statusTitle.textContent = data.repair_history.length > 0 ? 'Self-Corrected & Succeeded' : 'Executed Successfully (Zero-Shot)';
        statusSubtitle.textContent = data.repair_history.length > 0
          ? `Engine resolved ${data.repair_history.length} failure(s) through typed repair prompts.`
          : 'Query passed AST guardrails, catalog validation, and semantic sanity checks on first try.';
      } else {
        statusCard.className = 'p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-rose-950/20 border-rose-500/30 text-rose-300';
        statusIcon.className = 'w-10 h-10 rounded-xl bg-rose-500/20 text-rose-400 flex items-center justify-center text-lg';
        statusIcon.innerHTML = '<i class="fa-solid fa-circle-xmark"></i>';
        statusTitle.textContent = 'Execution Failed (Bounded Limit)';
        statusSubtitle.textContent = `Maximum retry attempts (${data.iterations}) exhausted without passing all validation gates.`;
      }

      document.getElementById('iterBadge').textContent = data.iterations;
      document.getElementById('rowsBadge').textContent = data.results ? data.results.length : 0;

      // Repair History
      const histContainer = document.getElementById('repairHistoryContainer');
      const histList = document.getElementById('repairHistoryList');
      histList.innerHTML = '';

      if (data.repair_history && data.repair_history.length > 0) {
        histContainer.classList.remove('hidden');
        data.repair_history.forEach(item => {
          let badgeColor = 'bg-amber-500/20 text-amber-400 border-amber-500/30';
          let icon = 'fa-code';
          if (item.failure_type === 'schema') {
            badgeColor = 'bg-purple-500/20 text-purple-400 border-purple-500/30';
            icon = 'fa-table';
          } else if (item.failure_type === 'semantic') {
            badgeColor = 'bg-cyan-500/20 text-cyan-400 border-cyan-500/30';
            icon = 'fa-brain';
          }

          const card = document.createElement('div');
          card.className = 'p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex items-start space-x-3 text-xs';
          card.innerHTML = `
            <div class="mt-0.5 px-2 py-0.5 rounded border text-[11px] font-bold uppercase tracking-wider flex items-center gap-1.5 ${badgeColor}">
              <i class="fa-solid ${icon}"></i>
              <span>${item.failure_type} Error</span>
            </div>
            <div class="flex-1">
              <span class="text-slate-400 font-semibold">Attempt ${item.attempt}:</span>
              <p class="text-slate-200 mt-0.5 font-mono text-[11px]">${item.error_message}</p>
            </div>
          `;
          histList.appendChild(card);
        });
      } else {
        histContainer.classList.add('hidden');
      }

      // Final SQL Code block
      const codeEl = document.getElementById('sqlCodeBlock');
      codeEl.textContent = data.final_sql || '-- No SQL generated';
      Prism.highlightElement(codeEl);

      // Table Results
      const thead = document.getElementById('tableHead');
      const tbody = document.getElementById('tableBody');
      thead.innerHTML = '';
      tbody.innerHTML = '';

      if (data.results && data.results.length > 0) {
        const cols = Object.keys(data.results[0]);
        let thHtml = '<tr>';
        cols.forEach(c => thHtml += `<th class="px-4 py-2.5 font-semibold">${c}</th>`);
        thHtml += '</tr>';
        thead.innerHTML = thHtml;

        data.results.slice(0, 100).forEach(row => {
          let trHtml = '<tr class="hover:bg-slate-800/40 transition">';
          cols.forEach(c => {
            const val = row[c] === null ? '<span class="text-slate-500 italic">NULL</span>' : row[c];
            trHtml += `<td class="px-4 py-2 font-mono text-slate-300">${val}</td>`;
          });
          trHtml += '</tr>';
          tbody.innerHTML += trHtml;
        });
        document.getElementById('tableSummary').textContent = `Showing ${Math.min(data.results.length, 100)} of ${data.results.length} rows`;
      } else {
        thead.innerHTML = '<tr><th class="px-4 py-2.5">Status</th></tr>';
        tbody.innerHTML = '<tr><td class="px-4 py-4 text-center text-slate-400 italic">Result set contains 0 rows</td></tr>';
        document.getElementById('tableSummary').textContent = '0 rows returned';
      }
    }

    function copySql() {
      const sql = document.getElementById('sqlCodeBlock').textContent;
      navigator.clipboard.writeText(sql);
      const copyText = document.getElementById('copyText');
      copyText.textContent = 'Copied!';
      setTimeout(() => copyText.textContent = 'Copy SQL', 2000);
    }

    async function loadMetrics() {
      try {
        const res = await fetch('/api/metrics');
        const data = await res.json();
        const container = document.getElementById('metricsContent');
        if (!data.configurations) {
          container.innerHTML = '<p class="text-xs text-slate-400">Metrics not available.</p>';
          return;
        }
        const zs = data.configurations.zero_shot;
        const sso = data.configurations.syntax_schema_repair_only;
        const fp = data.configurations.full_pipeline;

        container.innerHTML = `
          <div class="grid grid-cols-3 gap-3 text-center">
            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800">
              <span class="text-[11px] text-slate-400 uppercase font-semibold">Zero-Shot</span>
              <div class="text-xl font-bold text-slate-300 mt-1">${zs.accuracy_pct}%</div>
              <span class="text-[11px] text-slate-500">${zs.avg_iterations} avg iter</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-950 border border-purple-900/40">
              <span class="text-[11px] text-purple-400 uppercase font-semibold">Syntax/Schema</span>
              <div class="text-xl font-bold text-purple-300 mt-1">${sso.accuracy_pct}%</div>
              <span class="text-[11px] text-purple-500">${sso.total_schema_repairs} schema fixes</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-950 border border-blue-900/40">
              <span class="text-[11px] text-blue-400 uppercase font-semibold">Full Pipeline</span>
              <div class="text-xl font-bold text-emerald-400 mt-1">${fp.accuracy_pct}%</div>
              <span class="text-[11px] text-blue-500">${fp.total_semantic_repairs} semantic fixes</span>
            </div>
          </div>
          <div class="p-3 rounded-xl bg-blue-950/20 border border-blue-500/20 text-xs text-blue-300 flex items-center justify-between">
            <span>Accuracy Gain over Zero-Shot:</span>
            <span class="font-bold text-emerald-400">+${(fp.accuracy_pct - zs.accuracy_pct).toFixed(1)}%</span>
          </div>
        `;
      } catch (err) {
        console.error(err);
      }
    }

    // Auto-load metrics on page load
    loadMetrics();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse, tags=["UI"])
@app.get("/ui", response_class=HTMLResponse, tags=["UI"])
def serve_ui():
    """Serves the interactive web UI."""
    return HTMLResponse(content=HTML_CONTENT)
