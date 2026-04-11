import sqlite3
import os

def test_starting_portfolio(client):
    resp = client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["cash"] == 10000.0
    assert body["holdings"] == []
    assert body["total_value"] == 10000.0
    assert body["total_pl"] == 0.0
    assert body["win_rate"] is None

def test_schema_created(tmp_db):
    conn = sqlite3.connect(str(tmp_db))
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    conn.close()
    assert "portfolio" in tables
    assert "holdings" in tables
    assert "trades" in tables
    assert "pl_history" in tables

def test_root_health(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "TradeWise API running"
