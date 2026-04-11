import os
import sqlite3
import pytest
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# Session-scoped fixtures (used by existing market / portfolio tests)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def tmp_db(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_tradewise.db"
    os.environ["TRADEWISE_DB_PATH"] = str(db_file)
    return db_file


@pytest.fixture(scope="session")
def client(tmp_db):
    from main import app
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Function-scoped in-memory fixtures (used by trade / portfolio-service tests)
# ---------------------------------------------------------------------------

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS portfolio (
    id         INTEGER PRIMARY KEY,
    cash       REAL    NOT NULL DEFAULT 10000.0
);

CREATE TABLE IF NOT EXISTS holdings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol     TEXT    NOT NULL,
    asset_type TEXT    NOT NULL,
    qty        REAL    NOT NULL,
    avg_cost   REAL    NOT NULL,
    UNIQUE(symbol, asset_type)
);

CREATE TABLE IF NOT EXISTS trades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol      TEXT    NOT NULL,
    asset_type  TEXT    NOT NULL,
    action      TEXT    NOT NULL,
    qty         REAL    NOT NULL,
    price       REAL    NOT NULL,
    total       REAL    NOT NULL,
    realized_pl REAL,
    timestamp   TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pl_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     TEXT    NOT NULL DEFAULT (datetime('now')),
    total_value   REAL    NOT NULL,
    cash          REAL    NOT NULL,
    total_pl      REAL    NOT NULL,
    realized_pl   REAL    NOT NULL DEFAULT 0.0,
    unrealized_pl REAL    NOT NULL DEFAULT 0.0
);
"""


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA_SQL)
    conn.execute("INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.00)")
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def trade_client(db):
    from main import app
    from db.database import get_db

    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
