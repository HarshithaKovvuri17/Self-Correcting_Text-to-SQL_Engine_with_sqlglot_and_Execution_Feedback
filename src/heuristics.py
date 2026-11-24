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
