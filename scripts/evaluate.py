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
