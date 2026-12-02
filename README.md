# 🚀 Self-Correcting Text-to-SQL Engine with sqlglot and Execution Feedback

Convert natural-language questions into SQL, execute the generated query, inspect the result, and automatically repair detected errors through a bounded feedback loop.

This project implements an **intelligent self-correcting Text-to-SQL pipeline** using an LLM, `sqlglot`, database execution feedback, schema-aware repair prompts, and semantic sanity checks.

Unlike traditional Text-to-SQL systems that stop after generating a query, this engine validates SQL queries, executes them against a database, identifies errors, and automatically attempts to correct them.

## 📌 Project Overview

Traditional Text-to-SQL systems can generate queries that look valid but still fail because of incorrect column names, mismatched foreign keys, unsafe SQL operations, or logically incorrect joins. Some errors are especially difficult to detect because the query executes successfully while returning misleading results.

This project addresses these issues through three specialized validation and repair stages:

- 🔍 **Syntax and Security Validation:** Parses generated SQL into an Abstract Syntax Tree (AST) and permits only read-only `SELECT` queries.
- 🗄️ **Schema-Aware Validation:** Uses database execution errors and schema information to identify invalid table or column references.
- 🧠 **Semantic Result Validation:** Applies result-based heuristics to detect suspicious outputs such as unusually large result sets, unexpected empty results, and NULL-only aggregations.

When a failure is detected, the engine creates a repair prompt specific to that failure type, includes relevant diagnostics and previous attempts, and asks the language model to generate a corrected query.

The process is bounded to a maximum of **3 attempts**.

## ⚙️ How It Works

```mermaid
flowchart TD
    A[User enters a natural-language question] --> B[LLM generates SQL]
    B --> C[sqlglot parses SQL and applies read-only guardrails]
    C -->|Invalid syntax or unsafe SQL| D[Syntax repair prompt]
    D --> B
    C -->|Valid SELECT query| E[Execute query against database]
    E -->|Schema or execution error| F[Schema repair prompt with catalog DDL]
    F --> B
    E -->|Query executes| G[Semantic sanity checks]
    G -->|Suspicious result| H[Semantic repair prompt with diagnostics]
    H --> B
    G -->|Checks pass| I[Return SQL, rows, and repair history]
    D -->|3 attempts exhausted| J[Return failure]
    F -->|3 attempts exhausted| J
    H -->|3 attempts exhausted| J
```

### 1️⃣ SQL Generation

The user submits a question in plain English. The LLM uses the database schema and project-specific instructions to generate a PostgreSQL-compatible SQL query.

### 2️⃣ AST Validation and Read-Only Guardrails

The generated SQL is cleaned and parsed with `sqlglot`. The guardrail layer checks that the statement is a permitted read-only query.

Destructive statements such as `DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, and `TRUNCATE`, as well as multi-statement input, are rejected before database execution.

### 3️⃣ Database Execution and Schema Feedback

A valid query is executed against the configured database.

If execution fails because of an invalid table or column reference, the engine records the database error and supplies the schema DDL to a schema-specific repair prompt.

### 4️⃣ Semantic Sanity Checks

A query can execute successfully and still produce suspicious results. The semantic validation layer checks for:

- 📊 **Unusually Large Result Sets:** More than 1,000 rows can indicate a missing join condition or Cartesian product.
- 🔎 **Unexpected Empty Results:** Entity-oriented questions that return zero rows are checked for potentially over-restrictive filters or casing mismatches.
- ⚠️ **NULL-Only Aggregations:** A single-row aggregation containing only NULL values is flagged for inspection.
- 🎯 **Unbounded Top-N Results:** A question requesting the top N records is checked for a missing `LIMIT`.

When a heuristic identifies a suspicious result, the engine supplies the reason and a preview of returned rows to the semantic repair prompt.

### 5️⃣ Bounded Self-Correction

The engine records each attempt, failure category, and diagnostic message. It uses this history to guide subsequent repairs and avoid repeating previous mistakes.

The repair process stops after a maximum of **3 attempts**, whether it succeeds or fails.

## ✨ Key Features

- 🤖 Natural-language-to-SQL generation.
- 🔄 Specialized syntax, schema, and semantic repair cycles.
- 🔍 `sqlglot` AST parsing and read-only SQL guardrails.
- 🔐 Rejection of destructive and multi-statement SQL.
- 🗄️ Schema-aware repair using database catalog DDL.
- 🧠 Semantic checks for Cartesian products, unexpected empty results, NULL aggregations, and unbounded Top-N queries.
- 🔁 Bounded retry loop with a maximum of 3 attempts.
- 📝 Repair history containing attempt number, failure type, and diagnostic message.
- ⚡ Three selectable execution modes: full pipeline, syntax/schema repair only, and zero-shot.
- 🌐 FastAPI endpoints for query execution, health checks, schema information, evaluation data, and metrics.
- 💻 Interactive browser-based query interface.
- 🧪 Automated tests and a 30-question evaluation dataset.
- 🐳 Docker Compose configuration for running the API with PostgreSQL.

## 🗄️ Database Design

The included ecommerce database is intentionally designed with schema details that can challenge a Text-to-SQL model.

| Table | Columns | Important Schema Details |
|---|---|---|
| `customers` | `customer_id`, `name`, `region` | Primary key is `customer_id`; `region` can be NULL. |
| `orders` | `id`, `cust_id`, `order_date`, `total_amount`, `status` | `cust_id` references `customers.customer_id`. |
| `line_items` | `id`, `order_id`, `product_name`, `qty`, `unit_price` | `order_id` references `orders.id`. |

The seed dataset contains:

- 👥 120 customers
- 📦 600 orders
- 🛒 1,805 line items

These tables provide realistic join paths and deliberate schema traps.

For example, customers must be joined to orders using:

```sql
customers.customer_id = orders.cust_id
```

Line items must be connected through:

```sql
orders.id = line_items.order_id
```

## 🔀 Pipeline Modes

The API supports three modes through the `mode` field:

| Mode | Behavior |
|---|---|
| `full_pipeline` | Runs SQL guardrails, database execution, schema repair, and semantic sanity checks. |
| `syntax_schema_only` | Uses syntax/security validation and schema/execution feedback without semantic result repair. |
| `zero_shot` | Generates and executes a query without the repair pipeline. |

💡 Use `full_pipeline` to run the complete self-correction workflow.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| 🐍 Python | Core application logic and orchestration |
| 🤖 OpenAI API | Language-model-based SQL generation and repair |
| 🔍 sqlglot | SQL parsing, AST inspection, and PostgreSQL SQL validation |
| ⚡ FastAPI | REST API and interactive web application |
| 🐘 PostgreSQL | Primary relational database |
| 🗃️ SQLite | Local fallback database |
| 📦 Pydantic | Request and response data validation |
| 🧪 pytest | Automated testing |
| 🐳 Docker | Application containerization |
| 🔗 Docker Compose | Multi-container application setup |

## 📁 Project Structure

```text
Self-Correcting_Text-to-SQL_Engine_with_sqlglot_and_Execution_Feedback/
│
├── api/
│   ├── __init__.py
│   └── main.py                  # FastAPI application, API routes, and web interface
│
├── data/
│   └── eval_set.json            # 30 natural-language evaluation questions and gold SQL
│
├── results/
│   └── evaluation_metrics.json  # Stored benchmark metrics
│
├── scripts/
│   ├── generate_seed.py         # Generates the sample ecommerce dataset
│   ├── seed_db.sql               # Creates and populates the database tables
│   ├── evaluate.py               # Runs the three-mode evaluation benchmark
│   ├── verify_eval_set.py        # Validates the evaluation dataset
│   └── test_all.py               # Runs project-level requirement checks
│
├── src/
│   ├── __init__.py
│   ├── agent.py                  # LLM client, orchestration, and repair loop
│   ├── db.py                     # Database connection, seeding, and query execution
│   ├── guardrails.py              # SQL cleaning, AST validation, and read-only checks
│   ├── heuristics.py              # Semantic result validation rules
│   └── prompts.py                 # SQL generation and specialized repair prompts
│
├── tests/
│   ├── __init__.py
│   ├── test_agent_loop.py         # Repair-loop and retry behavior tests
│   ├── test_api.py                # FastAPI endpoint tests
│   ├── test_guardrails.py         # SQL security and AST validation tests
│   ├── test_heuristics.py         # Semantic sanity-check tests
│   └── test_schema_repair.py      # Schema error detection and repair tests
│
├── .env.example                   # Environment variable template
├── .gitignore
├── Dockerfile                     # FastAPI application image
├── docker-compose.yml             # PostgreSQL and API services
├── ecommerce_messy.db             # Included SQLite database
├── requirements.txt               # Python dependencies
├── testing.md                     # Detailed testing commands and scenarios
└── README.md
```

## 🚀 Getting Started

### 📋 Prerequisites

Install the following:

- Python 3.10 or later
- pip
- Git
- Docker Desktop and Docker Compose (only if using the containerized setup)
- An OpenAI API key for live LLM-based generation and repair

### 1. 📥 Clone the Repository

```bash
git clone <your-repository-url>
cd Self-Correcting_Text-to-SQL_Engine_with_sqlglot_and_Execution_Feedback
```

If you have downloaded the project ZIP instead, extract it and open the extracted project folder in VS Code.

### 2. 🐍 Create and Activate a Virtual Environment

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. 📦 Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. 🔑 Configure Environment Variables

Create a `.env` file from the provided example.

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Open `.env` and configure the values:

```env
OPENAI_API_KEY=your_openai_api_key_here
LLM_MODEL=gpt-4o-mini

DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=postgres
DB_NAME=ecommerce_messy

USE_SQLITE=false
SQLITE_DB_PATH=ecommerce_messy.db

API_HOST=0.0.0.0
API_PORT=8000
DEBUG=false
```

Replace the placeholder with your own API key to enable live OpenAI model calls. Keep the `.env` file private and never commit real credentials.

The application also contains a deterministic fallback generation path used when a live LLM client is not configured or cannot be reached. This allows the included evaluation and test workflows to exercise the application without relying on a successful external model call.

## ▶️ Running the Application

### Option A: 💻 Run Locally

From the project root, start the API:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

Open these URLs in your browser:

| Page | URL | Purpose |
|---|---|---|
| 🌐 Interactive Application | `http://localhost:8000/` | Submit questions and inspect generated SQL and results. |
| 📖 API Documentation | `http://localhost:8000/docs` | Explore and execute API endpoints using Swagger UI. |
| ❤️ Health Check | `http://localhost:8000/health` | Check application and database health. |

### Option B: 🐳 Run with Docker Compose

Docker Compose starts PostgreSQL and the FastAPI application.

1. Make sure Docker Desktop is running.
2. Configure `OPENAI_API_KEY` in your environment or in the `.env` file.
3. From the project root, run:

```bash
docker compose up --build -d
```

Check the services:

```bash
docker compose ps
```

View application logs:

```bash
docker compose logs -f api
```

Open `http://localhost:8000/` to use the application.

Stop the containers:

```bash
docker compose down
```

To stop the containers and remove the PostgreSQL data volume as well:

```bash
docker compose down -v
```

⚠️ **Note:** The `-v` option deletes the database volume created by Docker Compose. Use it only when you intentionally want to reset the containerized database.

## 💡 Using the Application

1. Open `http://localhost:8000/`.
2. Enter a question in natural language, such as:

   ```text
   Which customers have placed at least one order? Return their customer IDs and names.
   ```

3. Select a pipeline mode. Choose `full_pipeline` to enable all validation and repair stages.
4. Execute the query.
5. Review the generated SQL, returned rows, number of attempts, and repair history.
6. Try the built-in scenarios to observe how the engine handles schema mismatches, Cartesian joins, filter mismatches, and destructive SQL.

### 📝 Example Questions

```text
Which customers have placed at least one order?
```

```text
Show the total revenue generated by each customer.
```

```text
List the products purchased by customers from New York.
```

```text
What are the top 5 products by total quantity sold?
```

The actual output depends on the database contents and the configured model or fallback generation path.

## 🌐 API Reference

The FastAPI application exposes the following endpoints:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the interactive web interface. |
| `GET` | `/ui` | Serves the interactive web interface. |
| `GET` | `/health` | Reports application and database health. |
| `POST` | `/api/query` | Generates, validates, executes, and optionally repairs a SQL query. |
| `GET` | `/api/metrics` | Returns the stored evaluation metrics. |
| `GET` | `/api/eval-set` | Returns the evaluation questions. |
| `GET` | `/api/schema` | Returns the database schema information. |

### 🔹 Execute a Natural-Language Query

**Request**

```http
POST /api/query
Content-Type: application/json
```

```json
{
  "question": "Which customers have placed at least one order? Return their customer IDs and names.",
  "mode": "full_pipeline"
}
```

**Example Response Shape**

```json
{
  "status": "success",
  "final_sql": "SELECT DISTINCT c.customer_id, c.name FROM customers AS c JOIN orders AS o ON c.customer_id = o.cust_id",
  "results": [
    {
      "customer_id": 1,
      "name": "Example Customer"
    }
  ],
  "iterations": 2,
  "repair_history": [
    {
      "attempt": 1,
      "failure_type": "schema",
      "error_message": "Example schema validation error"
    }
  ]
}
```

The response includes:

- `status`: Whether the query completed successfully.
- `final_sql`: The final SQL statement produced by the pipeline.
- `results`: Rows returned by the database.
- `iterations`: Number of attempts used.
- `repair_history`: Recorded failures and repair diagnostics.

The response values above illustrate the response structure; actual SQL, rows, and diagnostics depend on the submitted question and database state.

### 🔹 Test the API from a Terminal

**Health Check**

```bash
curl http://localhost:8000/health
```

**Submit a Query**

```bash
curl -X POST "http://localhost:8000/api/query" \
  -H "Content-Type: application/json" \
  -d "{\"question\":\"Which customers have placed at least one order?\",\"mode\":\"full_pipeline\"}"
```

**Retrieve Benchmark Metrics**

```bash
curl http://localhost:8000/api/metrics
```

**Retrieve the Schema**

```bash
curl http://localhost:8000/api/schema
```

## 📊 Evaluation and Benchmark Results

The project includes `data/eval_set.json`, a benchmark dataset containing 30 natural-language questions paired with their expected SQL queries.

The evaluation script compares generated query results against the expected results in three modes:

1. **Zero-shot:** No repair pipeline.
2. **Syntax/schema repair only:** Applies SQL validation and schema/execution repair.
3. **Full pipeline:** Adds semantic result validation and repair.

Run the benchmark from the project root:

```bash
python scripts/evaluate.py
```

The script writes the resulting metrics to:

```text
results/evaluation_metrics.json
```

### 🏆 Included Evaluation Snapshot

The metrics currently stored in the repository are:

| Configuration | Accuracy | Average Iterations | Additional Metric |
|---|---:|---:|---|
| Zero-shot | 53.33% | 1.00 | — |
| Syntax/schema repair only | 96.67% | 1.43 | 13 schema repairs |
| Full pipeline | 100.00% | 1.47 | 1 semantic repair |

These figures are the **included evaluation snapshot** from the project's local 30-question benchmark.

Run `scripts/evaluate.py` to regenerate the metrics in your own environment. Results can vary with the model, database state, and configuration.

## 🧪 Testing

Run the complete automated test suite:

```bash
python -m pytest tests -v
```

Run the project-level verification script:

```bash
python scripts/test_all.py
```

Validate the evaluation dataset:

```bash
python scripts/verify_eval_set.py
```

For detailed PowerShell commands, API test examples, Docker checks, and guided UI scenarios, see [`testing.md`](testing.md).

## 🙌 Acknowledgements

This project brings together natural-language processing with database execution feedback, SQL parsing, schema-aware prompting, and result validation to demonstrate a practical approach to more reliable Text-to-SQL systems.

---

⭐ **If you find this project interesting, consider giving the repository a star!**