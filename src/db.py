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
            "undefinedcolumn",
            "undefinedtable",
            "unknown column",
            "column",
            "relation"
        ]
        return any(kw in lower_err for kw in schema_keywords)

    def execute_query(self, sql_string: str) -> Dict[str, Any]:
        """
        Executes a SQL query string safely and returns standardized results.

        Returns:
            dict containing:
                - 'success': bool
                - 'rows': list[dict]
                - 'error': str or None
                - 'error_type': 'schema' | 'execution' | None
                - 'row_count': int
        """
        conn = None
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute(sql_string)

            if cursor.description:
                columns = [col[0] for col in cursor.description]
                raw_rows = cursor.fetchall()
                rows = []
                for row in raw_rows:
                    if isinstance(row, sqlite3.Row):
                        rows.append(dict(row))
                    elif isinstance(row, (tuple, list)):
                        rows.append(dict(zip(columns, row)))
                    elif isinstance(row, dict):
                        rows.append(row)
                    else:
                        rows.append(dict(zip(columns, list(row))))
            else:
                rows = []

            if not self.use_sqlite:
                conn.commit()

            return {
                "success": True,
                "rows": rows,
                "error": None,
                "error_type": None,
                "row_count": len(rows)
            }

        except Exception as e:
            if conn and not self.use_sqlite:
                try:
                    conn.rollback()
                except Exception:
                    pass

            error_msg = str(e)
            error_type = "schema" if self.is_schema_error(error_msg) else "execution"

            return {
                "success": False,
                "rows": [],
                "error": error_msg,
                "error_type": error_type,
                "row_count": 0
            }
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def seed_if_needed(self, seed_sql_path: str = "scripts/seed_db.sql") -> bool:
        """Seeds the database from seed_sql_path if tables are missing or empty."""
        try:
            # Check row count of customers
            check = self.execute_query("SELECT COUNT(*) AS cnt FROM customers;")
            if check["success"] and check["rows"] and check["rows"][0]["cnt"] >= 100:
                return True
        except Exception:
            pass

        return self.seed_database(seed_sql_path)

    def seed_database(self, seed_sql_path: str = "scripts/seed_db.sql") -> bool:
        """Executes seed SQL script on the target database."""
        seed_file = Path(seed_sql_path)
        if not seed_file.exists():
            return False

        content = seed_file.read_text(encoding="utf-8")

        if self.use_sqlite:
            # Convert PostgreSQL dialect in seed script to SQLite dialect
            # Remove PostgreSQL procedural blocks and CASCADE
            clean_sql = re.sub(r"DO\s*\$\$[\s\S]*?\$\$;", "", content, flags=re.IGNORECASE)
            clean_sql = re.sub(r"SELECT\s+setval\([^;]+;", "", clean_sql, flags=re.IGNORECASE)
            clean_sql = clean_sql.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
            clean_sql = clean_sql.replace("CASCADE;", ";")
            clean_sql = clean_sql.replace("NUMERIC(10, 2)", "REAL")

            conn = sqlite3.connect(self.sqlite_path)
            try:
                cursor = conn.cursor()
                cursor.executescript(clean_sql)
                conn.commit()
                return True
            finally:
                conn.close()
        else:
            # Execute on PostgreSQL
            import psycopg2
            conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                dbname=DB_NAME
            )
            try:
                conn.autocommit = True
                with conn.cursor() as cur:
                    cur.execute(content)
                return True
            finally:
                conn.close()


# Default singleton manager instance
db_manager = DatabaseManager()
