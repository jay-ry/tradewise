import sqlite3
import os
from pathlib import Path

def _db_path() -> str:
    override = os.environ.get("TRADEWISE_DB_PATH")
    if override:
        return override
    return str(Path(__file__).parent / "tradewise.db")

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS portfolio (
            id         INTEGER PRIMARY KEY,
            cash       REAL    NOT NULL DEFAULT 10000.0,
            created_at TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS holdings (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol     TEXT    NOT NULL,
            market     TEXT    NOT NULL CHECK(market IN ('stocks', 'crypto')),
            quantity   REAL    NOT NULL,
            avg_cost   REAL    NOT NULL,
            created_at TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT    NOT NULL DEFAULT (datetime('now')),
            UNIQUE(symbol, market)
        );

        CREATE TABLE IF NOT EXISTS trades (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT    NOT NULL,
            market      TEXT    NOT NULL CHECK(market IN ('stocks', 'crypto')),
            action      TEXT    NOT NULL CHECK(action IN ('buy', 'sell')),
            quantity    REAL    NOT NULL,
            price       REAL    NOT NULL,
            total       REAL    NOT NULL,
            realized_pl REAL,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS pl_history (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            total_value REAL    NOT NULL,
            cash        REAL    NOT NULL,
            total_pl    REAL    NOT NULL,
            snapshot_at TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.0);
    """)
    conn.commit()
    conn.close()
