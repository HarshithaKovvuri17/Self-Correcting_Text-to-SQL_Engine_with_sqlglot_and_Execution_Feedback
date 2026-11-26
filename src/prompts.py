"""Typed Prompt Templates for Initial Generation and Specialized Repair Cycles."""

import json
from typing import List, Dict, Any, Optional

SYSTEM_PROMPT = """You are an expert PostgreSQL database engineer.
Your task is to translate natural language questions into accurate, executable PostgreSQL SELECT queries.

Database Schema Information:
1. Table 'customers':
   - 'customer_id' (INTEGER PRIMARY KEY) -> Notice: column name is 'customer_id', NOT 'id'.
   - 'name' (VARCHAR(100))
   - 'region' (VARCHAR(50) NULLABLE) -> Notice: region can be NULL.
2. Table 'orders':
   - 'id' (INTEGER PRIMARY KEY)
   - 'cust_id' (INTEGER NOT NULL REFERENCES customers(customer_id)) -> Notice: Foreign key to customers is 'cust_id', NOT 'customer_id'.
   - 'order_date' (DATE NOT NULL)
   - 'total_amount' (NUMERIC(10, 2) NOT NULL) -> Notice: Denormalized total amount.
   - 'status' (VARCHAR(20))
3. Table 'line_items':
   - 'id' (INTEGER PRIMARY KEY)
   - 'order_id' (INTEGER NOT NULL REFERENCES orders(id))
   - 'product_name' (VARCHAR(100) NOT NULL)
   - 'qty' (INTEGER NOT NULL)
   - 'unit_price' (NUMERIC(10, 2) NOT NULL)

Critical Rules:
1. Respond ONLY with the raw SQL query. Do NOT use markdown code blocks (no ``` or ```sql). Do NOT include conversational explanations.
2. Generate ONLY read-only SELECT queries (or CTEs starting with WITH). Never generate DROP, DELETE, UPDATE, INSERT, ALTER, or TRUNCATE.
3. Be mindful of column names: customers.customer_id vs orders.cust_id.
4. When calculating revenue, use orders.total_amount for order-level revenue or line_items.qty * line_items.unit_price for item-level calculations.
"""


def format_prior_attempts(history: List[Dict[str, Any]]) -> str:
    """Format history of previous attempts to avoid loops."""
    if not history:
        return "None"
    lines = []
    for item in history:
        lines.append(
            f"- Attempt {item.get('attempt')}: Failed with [{item.get('failure_type')} error] - "
            f"Details: {item.get('error_message')}"
        )
    return "\n".join(lines)


def get_initial_prompt(question: str, schema_ddl: str) -> str:
    """Initial generation prompt."""
    return f"""Database Schema Catalog:
{schema_ddl}

User Question: "{question}"

Instructions:
Generate the optimal PostgreSQL SELECT query to answer the question above.
Output ONLY the SQL string. No markdown fences, no explanatory text."""


def get_syntax_repair_prompt(
    question: str,
    malformed_sql: str,
    error_message: str,
    attempt: int,
    history: List[Dict[str, Any]]
) -> str:
    """
    Syntax Repair Prompt: Focuses on AST parsing failure and syntax rules.
    Includes the malformed SQL, sqlglot parse error, and standard PostgreSQL dialect rules.
    """
    history_str = format_prior_attempts(history)
    return f"""[SYNTAX REPAIR CYCLE - Attempt {attempt} of 3]

Original User Question: "{question}"

Your previous query failed AST parsing and syntax validation:
```
{malformed_sql}
```

Parser Error Diagnostic:
{error_message}

Prior Failure History:
{history_str}

PostgreSQL Syntax & Dialect Rules:
1. The query MUST be a valid, well-formed PostgreSQL SELECT statement.
2. Ensure all commas, parentheses, quotes, and keywords (SELECT, FROM, WHERE, GROUP BY, ORDER BY) are correctly placed.
3. Do NOT use non-standard vendor dialect functions.
4. Do NOT attempt multi-statement queries or non-SELECT operations.
5. Do NOT repeat previous mistakes.

Fix the query syntax. Output ONLY the raw corrected SQL query."""


def get_schema_repair_prompt(
    question: str,
    invalid_sql: str,
    error_message: str,
    schema_ddl: str,
    attempt: int,
    history: List[Dict[str, Any]]
) -> str:
    """
    Schema Repair Prompt: Focuses on catalog mismatches (undefined columns/tables).
    Includes the invalid SQL, DB engine error, and the full schema DDL.
    """
    history_str = format_prior_attempts(history)
    return f"""[SCHEMA REPAIR CYCLE - Attempt {attempt} of 3]

Original User Question: "{question}"

Your previous query executed but failed database schema validation:
```
{invalid_sql}
```

Database Engine Error:
{error_message}

Full Database Catalog Schema DDL:
{schema_ddl}

Important Schema Disambiguation Hints:
- The primary key of 'customers' is 'customer_id' (NOT 'id').
- The foreign key in 'orders' referencing 'customers' is 'cust_id' (NOT 'customer_id').
- 'customers.region' is nullable; handle NULLs appropriately.
- To join 'customers' and 'orders', use: customers.customer_id = orders.cust_id.
- To join 'orders' and 'line_items', use: orders.id = line_items.order_id.

Prior Failure History:
{history_str}

Use the schema catalog above to fix all table and column references.
Output ONLY the raw corrected SQL query."""


def get_semantic_repair_prompt(
    question: str,
    suspicious_sql: str,
    heuristic_reason: str,
    sample_rows: List[Dict[str, Any]],
    attempt: int,
    history: List[Dict[str, Any]]
) -> str:
    """
    Semantic Repair Prompt: Focuses on logical bugs that execute cleanly but produce bad data.
    Includes the valid (but suspicious) SQL, original question, heuristic failure reason, and sample rows.
    """
    sample_preview = json.dumps(sample_rows[:3], indent=2, default=str) if sample_rows else "[] (0 rows returned)"
    history_str = format_prior_attempts(history)

    return f"""[SEMANTIC REPAIR CYCLE - Attempt {attempt} of 3]

Original User Question: "{question}"

Your query executed successfully, but our semantic sanity heuristic flagged the results as logically suspicious:
```
{suspicious_sql}
```

Semantic Suspicion Diagnosis:
{heuristic_reason}

Returned Result Preview:
{sample_preview}

Prior Failure History:
{history_str}

Semantic Guidance:
- If 0 rows were returned, check your WHERE filters: verify date ranges, string casing (e.g., ILIKE vs LIKE, exact capitalization), or region naming.
- If a Cartesian product occurred (>1000 rows), verify JOIN conditions. Did you join customers directly to line_items without going through orders?
- If an aggregation returned NULL, verify whether the column has nulls or if the WHERE clause filtered out all relevant rows.

Revise the SQL query to produce semantically correct data for the user question.
Output ONLY the raw corrected SQL query."""
