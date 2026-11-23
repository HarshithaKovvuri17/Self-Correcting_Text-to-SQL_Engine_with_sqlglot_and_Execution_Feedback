"""SQL Guardrails and AST Parsing using sqlglot."""

import re
from typing import Dict, Any, Optional
import sqlglot
from sqlglot import parse_one, parse, exp
from sqlglot.errors import ParseError

# Destructive AST node types forbidden under read-only policy
DESTRUCTIVE_EXP_TYPES = (
    exp.Drop,
    exp.Delete,
    exp.Update,
    exp.Insert,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
)

DISALLOWED_KEYWORDS = {
    "DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE",
    "GRANT", "REVOKE", "EXEC", "EXECUTE", "MERGE"
}


def clean_sql_input(raw_sql: str) -> str:
    """
    Strips markdown code fences, comments, and excessive whitespace.
    Handles blocks like ```sql ... ```, ``` ... ```, or standalone text.
    """
    if not raw_sql:
        return ""
    text = raw_sql.strip()

    # Match code blocks: ```optional_lang ... ```
    if text.startswith("```"):
        # Remove opening fence
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*\n?", "", text)
        # Remove closing fence
        text = re.sub(r"\n?\s*```\s*$", "", text)
        text = text.strip()

    # Also clean any inline backticks: `SELECT ...`
    if text.startswith("`") and text.endswith("`"):
        text = text.strip("`").strip()

    # If the text has prose before SELECT / WITH, extract the query
    if not text.upper().startswith("SELECT") and not text.upper().startswith("WITH"):
        select_match = re.search(r"\b(SELECT\b[\s\S]+)$", text, flags=re.IGNORECASE)
        if select_match:
            text = select_match.group(1).strip()

    return text.strip()


def validate_and_guard_sql(sql_string: str) -> Dict[str, Any]:
    """
    Validates that a SQL string is safe and syntactically correct.

    Checks:
    1. Pre-processes and cleans markdown code fences.
    2. Validates syntax using sqlglot AST parser.
    3. Rejects any non-SELECT statements (DROP, DELETE, UPDATE, INSERT, ALTER, etc.).
