"""SQLite access layer for the expense tracker.

Kept intentionally tiny: one table, raw parameterized SQL (no ORM).
A fresh connection is created per request to stay safe across Flask's
threaded dev server.
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    amount     REAL    NOT NULL,
    category   TEXT    NOT NULL,
    date       TEXT    NOT NULL,          -- ISO YYYY-MM-DD
    note       TEXT,
    created_at TEXT    NOT NULL           -- ISO timestamp, server-set
);
CREATE INDEX IF NOT EXISTS idx_expenses_date     ON expenses(date);
CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category);
"""


def get_connection():
    """Return a new SQLite connection with row access by column name."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Create the schema if it doesn't exist yet (idempotent)."""
    with get_connection() as conn:
        conn.executescript(_SCHEMA)


def row_to_dict(row):
    """Convert a sqlite3.Row into a plain JSON-serializable dict."""
    if row is None:
        return None
    return {
        "id": row["id"],
        "title": row["title"],
        "amount": row["amount"],
        "category": row["category"],
        "date": row["date"],
        "note": row["note"],
        "created_at": row["created_at"],
    }
