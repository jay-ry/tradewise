import sqlite3
import os
from pathlib import Path
from typing import Annotated, Generator
from fastapi import Depends

def _db_path() -> str:
    override = os.environ.get("TRADEWISE_DB_PATH")
    if override:
        return override
    return str(Path(__file__).parent / "tradewise.db")

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

DBDep = Annotated[sqlite3.Connection, Depends(get_db)]

def init_db():
    conn = get_connection()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS portfolio (
                id         INTEGER PRIMARY KEY,
                cash       REAL    NOT NULL DEFAULT 10000.0
            );

            CREATE TABLE IF NOT EXISTS holdings (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol     TEXT    NOT NULL,
                asset_type TEXT    NOT NULL CHECK(asset_type IN ('stocks', 'crypto')),
                qty        REAL    NOT NULL,
                avg_cost   REAL    NOT NULL,
                UNIQUE(symbol, asset_type)
            );

            CREATE TABLE IF NOT EXISTS trades (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol      TEXT    NOT NULL,
                asset_type  TEXT    NOT NULL CHECK(asset_type IN ('stocks', 'crypto')),
                action      TEXT    NOT NULL CHECK(action IN ('buy', 'sell')),
                qty         REAL    NOT NULL,
                price       REAL    NOT NULL,
                total       REAL    NOT NULL,
                realized_pl REAL,
                timestamp   TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS pl_history (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp    TEXT    NOT NULL DEFAULT (datetime('now')),
                total_value  REAL    NOT NULL,
                cash         REAL    NOT NULL,
                total_pl     REAL    NOT NULL,
                realized_pl  REAL    NOT NULL DEFAULT 0.0,
                unrealized_pl REAL   NOT NULL DEFAULT 0.0
            );

            CREATE TABLE IF NOT EXISTS algo_config (
                id              INTEGER PRIMARY KEY DEFAULT 1,
                enabled         INTEGER NOT NULL DEFAULT 0,
                last_action     TEXT,
                last_action_at  TEXT
            );

            INSERT OR IGNORE INTO algo_config (id, enabled) VALUES (1, 0);

            INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.0);
        """)
        # Safe migration: add order_id column to trades if not present
        cols = [r[1] for r in conn.execute("PRAGMA table_info(trades)").fetchall()]
        if "order_id" not in cols:
            conn.execute("ALTER TABLE trades ADD COLUMN order_id TEXT")
        # Safe migration: add source column (existing rows get 'manual' default)
        if "source" not in cols:
            conn.execute("ALTER TABLE trades ADD COLUMN source TEXT DEFAULT 'manual'")
        # Safe migration: add strategy column for algo trade tagging
        if "strategy" not in cols:
            conn.execute("ALTER TABLE trades ADD COLUMN strategy TEXT")
        conn.commit()
    finally:
        conn.close()
