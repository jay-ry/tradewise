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
    timestamp   TEXT    NOT NULL DEFAULT (datetime('now')),
    order_id    TEXT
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

CREATE TABLE IF NOT EXISTS algo_config (
    id              INTEGER PRIMARY KEY DEFAULT 1,
    enabled         INTEGER NOT NULL DEFAULT 0,
    last_action     TEXT,
    last_action_at  TEXT
);
"""


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA_SQL)
    conn.execute("INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.00)")
    conn.execute("INSERT OR IGNORE INTO algo_config (id, enabled) VALUES (1, 0)")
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


# ---------------------------------------------------------------------------
# AI mentor fixtures (used by test_ai_mentor.py)
# ---------------------------------------------------------------------------

from models.ai_models import (
    MentorRequest, TradeTrigger, Portfolio, Holding, MarketSnapshot, MarketItem
)


def make_holding(symbol="AAPL", qty=5.0, avg_cost=185.0, current_price=187.5, pl=12.5):
    return Holding(symbol=symbol, qty=qty, avg_cost=avg_cost, current_price=current_price, pl=pl)


def make_portfolio(**kwargs):
    defaults = dict(
        cash=8250.0,
        total_value=12480.0,
        total_pl=480.0,
        win_rate=0.62,
        holdings=[make_holding()]
    )
    defaults.update(kwargs)
    return Portfolio(**defaults)


def make_market_snapshot():
    return MarketSnapshot(
        stocks=[MarketItem(symbol="AAPL", price=187.5, change_pct=1.2)],
        crypto=[MarketItem(symbol="BTC", price=62400.0, change_pct=-0.8)],
    )


def make_trigger():
    return TradeTrigger(
        action="buy",
        asset="AAPL",
        market="stocks",
        quantity=5.0,
        price=187.5,
        total=937.5,
    )


@pytest.fixture
def coach_request():
    return MentorRequest(
        mode="coach",
        trigger=make_trigger(),
        portfolio=make_portfolio(),
        market_snapshot=make_market_snapshot(),
    )


@pytest.fixture
def analyst_request():
    return MentorRequest(
        mode="analyst",
        portfolio=make_portfolio(),
        market_snapshot=make_market_snapshot(),
    )
