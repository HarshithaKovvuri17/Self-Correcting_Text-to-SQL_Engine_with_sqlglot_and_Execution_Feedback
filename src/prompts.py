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
