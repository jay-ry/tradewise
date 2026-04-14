"""Tests for /algo/toggle and /algo/status endpoints (ALGO-01, ALGO-04)."""

def test_toggle_endpoint(trade_client):
    """POST /algo/toggle flips enabled flag."""
    # Initially disabled
    res = trade_client.get("/algo/status")
    assert res.status_code == 200
    assert res.json()["enabled"] is False

    # Toggle on
    res = trade_client.post("/algo/toggle")
    assert res.status_code == 200
    assert res.json()["enabled"] is True

    # Toggle off
    res = trade_client.post("/algo/toggle")
    assert res.status_code == 200
    assert res.json()["enabled"] is False

def test_status_fields(trade_client):
    """GET /algo/status returns enabled, last_action, last_action_at."""
    res = trade_client.get("/algo/status")
    assert res.status_code == 200
    data = res.json()
    assert "enabled" in data
    assert "last_action" in data
    assert "last_action_at" in data

def test_toggle_persists(trade_client):
    """Toggle state persists across requests."""
    trade_client.post("/algo/toggle")  # on
    res = trade_client.get("/algo/status")
    assert res.json()["enabled"] is True
