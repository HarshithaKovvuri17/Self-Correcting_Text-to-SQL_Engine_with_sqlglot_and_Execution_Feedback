"""Batch evaluation runner comparing Zero-Shot, Syntax/Schema Only, and Full Pipeline."""

import os
import sys
import json
import logging
from typing import List, Dict, Any, Tuple
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.db import db_manager
from src.agent import TextToSQLAgent

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("evaluate")


def normalize_value(val: Any) -> Any:
    """Normalize a database cell value for fair comparison."""
    if val is None:
        return None
    if isinstance(val, float):
        return round(val, 2)
    if isinstance(val, int):
        return val
    # Convert string representation if numeric
    val_str = str(val).strip()
    try:
        if "." in val_str:
            return round(float(val_str), 2)
        return int(val_str)
    except ValueError:
        return val_str.lower()


def normalize_row(row: Dict[str, Any]) -> Tuple:
    """Convert row values to a normalized tuple, ignoring column name aliasing discrepancies."""
    return tuple(sorted([normalize_value(v) for v in row.values()], key=lambda x: str(x)))


def results_match(
    generated_rows: List[Dict[str, Any]],
    gold_rows: List[Dict[str, Any]],
    ordered: bool = False
) -> bool:
    """Compares generated results against gold results."""
    if len(generated_rows) != len(gold_rows):
        return False
    if len(generated_rows) == 0:
        return True

    if ordered:
        for gen_row, gold_row in zip(generated_rows, gold_rows):
            gen_vals = [normalize_value(v) for v in gen_row.values()]
            gold_vals = [normalize_value(v) for v in gold_row.values()]
            if sorted([str(x) for x in gen_vals]) != sorted([str(x) for x in gold_vals]):
                return False
        return True
    else:
        gen_norm = sorted([normalize_row(r) for r in generated_rows], key=lambda x: str(x))
        gold_norm = sorted([normalize_row(r) for r in gold_rows], key=lambda x: str(x))
        return gen_norm == gold_norm


def run_evaluation(
    eval_set_path: str = "data/eval_set.json",
    output_path: str = "results/evaluation_metrics.json"
) -> Dict[str, Any]:
    """Runs the 3-phase evaluation on eval_set.json and writes metrics to JSON."""
    db_manager.seed_if_needed()

    eval_file = PROJECT_ROOT / eval_set_path
    if not eval_file.exists():
        raise FileNotFoundError(f"Evaluation set not found at {eval_file}")

    with open(eval_file, "r", encoding="utf-8") as f:
        eval_items = json.load(f)

    logger.info(f"Loaded {len(eval_items)} evaluation questions.")
    agent = TextToSQLAgent(db=db_manager)

    configurations = {
        "zero_shot": {
            "correct": 0,
            "total_iterations": 0,
            "schema_repairs": 0,
            "semantic_repairs": 0
        },
        "syntax_schema_repair_only": {
            "correct": 0,
            "total_iterations": 0,
            "schema_repairs": 0,
            "semantic_repairs": 0
        },
        "full_pipeline": {
            "correct": 0,
            "total_iterations": 0,
            "schema_repairs": 0,
            "semantic_repairs": 0
        }
    }

    total_questions = len(eval_items)

    for idx, item in enumerate(eval_items, 1):
        q_id = item["id"]
        question = item["question"]
        gold_sql = item["gold_sql"]
        is_ordered = "ORDER BY" in gold_sql.upper()

        gold_res = db_manager.execute_query(gold_sql)
        gold_rows = gold_res["rows"] if gold_res["success"] else []

        logger.info(f"[{idx}/{total_questions}] Evaluating Q{q_id}: {question[:50]}...")

        # 1. Zero-Shot
        res_zs = agent.run(question, mode="zero_shot")
        configurations["zero_shot"]["total_iterations"] += res_zs["iterations"]
        if res_zs["status"] == "success" and results_match(res_zs["results"], gold_rows, is_ordered):
            configurations["zero_shot"]["correct"] += 1

        # 2. Syntax / Schema Repair Only
        res_schema_only = agent.run(question, mode="syntax_schema_only")
        configurations["syntax_schema_repair_only"]["total_iterations"] += res_schema_only["iterations"]
        schema_repairs_count = sum(1 for h in res_schema_only["repair_history"] if h["failure_type"] == "schema")
        configurations["syntax_schema_repair_only"]["schema_repairs"] += schema_repairs_count
        if res_schema_only["status"] == "success" and results_match(res_schema_only["results"], gold_rows, is_ordered):
            configurations["syntax_schema_repair_only"]["correct"] += 1

        # 3. Full Pipeline
        res_full = agent.run(question, mode="full_pipeline")
        configurations["full_pipeline"]["total_iterations"] += res_full["iterations"]
        sem_repairs_count = sum(1 for h in res_full["repair_history"] if h["failure_type"] == "semantic")
        configurations["full_pipeline"]["semantic_repairs"] += sem_repairs_count
        if res_full["status"] == "success" and results_match(res_full["results"], gold_rows, is_ordered):
            configurations["full_pipeline"]["correct"] += 1

    # Format output according to Requirement 9 specification
    metrics = {
        "configurations": {
            "zero_shot": {
                "accuracy_pct": round((configurations["zero_shot"]["correct"] / total_questions) * 100, 2),
                "avg_iterations": round(configurations["zero_shot"]["total_iterations"] / total_questions, 2)
            },
            "syntax_schema_repair_only": {
                "accuracy_pct": round((configurations["syntax_schema_repair_only"]["correct"] / total_questions) * 100, 2),
                "avg_iterations": round(configurations["syntax_schema_repair_only"]["total_iterations"] / total_questions, 2),
                "total_schema_repairs": configurations["syntax_schema_repair_only"]["schema_repairs"]
            },
            "full_pipeline": {
                "accuracy_pct": round((configurations["full_pipeline"]["correct"] / total_questions) * 100, 2),
                "avg_iterations": round(configurations["full_pipeline"]["total_iterations"] / total_questions, 2),
                "total_semantic_repairs": configurations["full_pipeline"]["semantic_repairs"]
            }
        }
    }

    out_file = PROJECT_ROOT / output_path
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    logger.info(f"Evaluation complete! Metrics written to {out_file}")
    logger.info(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    run_evaluation()
