"""Database connection and query execution wrapper."""

import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Global configuration from environment
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_NAME = os.getenv("DB_NAME", "ecommerce_messy")
USE_SQLITE_ENV = os.getenv("USE_SQLITE", "false").lower() in ("true", "1", "yes")
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "ecommerce_messy.db")

SCHEMA_DDL = """
-- Table: customers
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY, -- NOTE: Primary key is 'customer_id', NOT 'id'
    name VARCHAR(100) NOT NULL,
    region VARCHAR(50) NULL          -- NOTE: 'region' allows NULL values
);

-- Table: orders
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    cust_id INTEGER NOT NULL REFERENCES customers(customer_id), -- NOTE: FK is 'cust_id', NOT 'customer_id'
    order_date DATE NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL, -- NOTE: Denormalized total order amount
    status VARCHAR(20) DEFAULT 'completed'
);

-- Table: line_items
CREATE TABLE line_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_name VARCHAR(100) NOT NULL,
    qty INTEGER NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL
);
""".strip()


class DatabaseManager:
    """Manages database connection, query execution, error classification, and catalog introspection."""

    def __init__(self, use_sqlite: Optional[bool] = None, sqlite_path: Optional[str] = None):
        self.sqlite_path = sqlite_path or SQLITE_DB_PATH
        if use_sqlite is not None:
            self.use_sqlite = use_sqlite
        elif USE_SQLITE_ENV:
            self.use_sqlite = True
        else:
            # Test if PostgreSQL is accessible
            self.use_sqlite = not self._test_postgres_connection()

    def _test_postgres_connection(self) -> bool:
        """Check if PostgreSQL service is reachable."""
        try:
            import psycopg2
            conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                dbname=DB_NAME,
                connect_timeout=2
            )
            conn.close()
            return True
        except Exception:
            return False

    def get_connection(self):
        """Returns a live connection to the active database (Postgres or SQLite)."""
        if not self.use_sqlite:
            try:
                import psycopg2
                return psycopg2.connect(
                    host=DB_HOST,
                    port=DB_PORT,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    dbname=DB_NAME
                )
            except Exception as e:
                # Fall back to SQLite if Postgres connection fails
                self.use_sqlite = True

        # SQLite connection
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        return conn

    def get_schema_ddl(self) -> str:
        """Returns clean catalog DDL string for LLM schema context."""
        return SCHEMA_DDL

    def is_schema_error(self, error_message: str) -> bool:
        """Classify if an error is a schema error (missing column, table, etc.)."""
        lower_err = error_message.lower()
        schema_keywords = [
            "does not exist",
            "no such column",
            "no such table",
