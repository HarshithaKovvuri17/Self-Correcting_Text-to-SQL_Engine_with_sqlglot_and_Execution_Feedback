"""Semantic Sanity Heuristics for Text-to-SQL results."""

import re
from typing import Dict, Any, List, Optional


def is_entity_expecting_question(question: str) -> bool:
    """
    Determines whether a question logically expects positive entities.
    Questions starting with or containing entity words ('who', 'which', 'list', 'show', 'what', 'top')
    expect results, unless explicitly asking boolean existence ('are there any', 'is there')
    or looking for negative anomalies ('never', 'does not equal', 'mismatch', 'zero').
    """
    q_lower = question.lower()
    
    # If explicitly asking if any exist, or checking for non-existence / discrepancies, 0 rows can be legitimate
    if re.search(r"\b(are there any|is there any|do any|check if|never|does not|mismatch|discrepancy|zero)\b", q_lower):
        return False
        
    entity_keywords = [
        "which", "who", "list", "show", "what", "find", "get", "display",
        "top", "highest", "lowest", "most", "least", "best"
    ]
    return any(re.search(rf"\b{kw}\b", q_lower) for kw in entity_keywords)


def is_aggregation_query(sql: str, question: str) -> bool:
    """Checks if the query or question is an aggregation (total revenue, average, count, etc.)."""
    sql_upper = sql.upper()
    q_lower = question.lower()
    
    agg_functions = ["SUM(", "AVG(", "COUNT(", "MIN(", "MAX("]
    has_sql_agg = any(fn in sql_upper for fn in agg_functions)
    
    agg_terms = ["total", "sum", "average", "avg", "revenue", "how much", "how many", "count"]
    has_q_agg = any(term in q_lower for term in agg_terms)
    
    return has_sql_agg or has_q_agg


def evaluate_semantic_sanity(sql: str, results: List[Dict[str, Any]], question: str) -> Dict[str, Any]:
    """
    Evaluates a successful SQL execution result for semantic suspicion.

    Heuristics:
    1. Cartesian Product Check:
       If row count > 1000 (exceeds individual table sizes by an order of magnitude),
       flag missing JOIN conditions.
    2. Unexpected Empty Results Check:
       If question implies entities exist but query returns 0 rows, flag overly
       restrictive filters or case sensitivity issues.
    3. Single Null Aggregation Check:
       If an aggregation query returns exactly one row with a NULL value, flag
       potential filter mismatches or erroneous aggregations.
    4. Top-N Unbounded Check:
       If question requests 'top N' entities but result returns significantly more
       rows without a LIMIT, flag missing LIMIT / ORDER BY.

    Params:
        sql (str): The executed SQL
        results (list of dict): The rows returned by the database
        question (str): The original user question

    Returns:
        dict containing 'is_suspicious' (bool) and 'reason' (str or None)
    """
    row_count = len(results)

    # Heuristic 1: Cartesian Product (Row count explosion > 1000)
    if row_count > 1000:
        return {
            "is_suspicious": True,
            "reason": f"Result set is unusually large ({row_count} rows > 1000). Check for missing JOIN conditions (Cartesian product) between tables."
        }

    # Heuristic 2: Unexpected Empty Results
    if row_count == 0 and is_entity_expecting_question(question):
        return {
            "is_suspicious": True,
            "reason": "Query returned 0 rows, but the question implies entities exist. Check WHERE clause filters (date ranges, exact string matches, case sensitivity, or status values)."
        }

    # Heuristic 3: Single Null Value in Aggregation
    if row_count == 1 and is_aggregation_query(sql, question):
        row = results[0]
        # Check if all returned values in this single row are None/NULL
        values = list(row.values()) if isinstance(row, dict) else list(row)
        if values and all(v is None for v in values):
            return {
                "is_suspicious": True,
                "reason": "Aggregation query returned exactly one NULL value. Check WHERE clause filters or column names in aggregation logic."
            }

    # Heuristic 4: Unbounded Top-N Query
    top_match = re.search(r"\btop\s+(\d+)\b", question.lower())
    if top_match:
        expected_top = int(top_match.group(1))
        # If result contains more than expected_top * 3 and > 10 rows
        if row_count > expected_top and "LIMIT" not in sql.upper():
            return {
                "is_suspicious": True,
                "reason": f"Question requested top {expected_top} entities, but query returned {row_count} rows without a LIMIT clause."
            }

    # Clean bill of health
    return {
        "is_suspicious": False,
        "reason": None
    }
