import time
from unittest.mock import patch, MagicMock

# --- Unit tests for services/market_data.py ---

def test_stocks_returns_price_fields():
    """Live test: AAPL must return valid price shape."""
    from services.market_data import get_stock_prices
    results = get_stock_prices(["AAPL"])
    assert len(results) >= 1
    item = results[0]
    assert item["symbol"] == "AAPL"
    assert isinstance(item["price"], float)
    assert item["price"] > 0
    assert "change_pct" in item

def test_invalid_symbol_skipped():
    """Invalid symbols must be silently dropped, not raise errors."""
    from services.market_data import get_stock_prices
    results = get_stock_prices(["INVALIDSYMBOL99999"])
    assert results == []

def test_cache_ttl():
    """Second call within 30s must not re-call yf.Ticker."""
    import services.market_data as md
    md._cache.clear()  # reset module-level cache
    mock_fi = MagicMock()
    mock_fi.last_price = 150.0
    mock_fi.previous_close = 148.0
    mock_ticker = MagicMock()
    mock_ticker.fast_info = mock_fi
    with patch("services.market_data.yf.Ticker", return_value=mock_ticker) as mock_yf:
        md.get_stock_prices(["AAPL"])
        md.get_stock_prices(["AAPL"])
        assert mock_yf.call_count == 1, "yf.Ticker should only be called once (cache hit on second call)"

def test_crypto_returns_price_fields():
    """Binance response is correctly parsed."""
    from services.market_data import get_crypto_prices
    import services.market_data as md
    md._cache.clear()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "symbol": "BTCUSDT",
        "lastPrice": "72839.0",
        "priceChangePercent": "1.05",
    }
    with patch("services.market_data.httpx.get", return_value=mock_response):
        results = get_crypto_prices(["bitcoin"])
    assert len(results) == 1
    item = results[0]
    assert item["symbol"] == "bitcoin"
    assert item["display_symbol"] == "BTC"
    assert item["price"] == 72839.0
    assert item["change_pct"] == round(1.05, 4)

def test_unknown_coin_skipped():
    """Unknown coin IDs not in COIN_TO_BINANCE must return []."""
    from services.market_data import get_crypto_prices
    import services.market_data as md
    md._cache.clear()
    results = get_crypto_prices(["notarealcoin"])
    assert results == []

def test_crypto_cache():
    """Second crypto call within 30s must not re-call httpx.get."""
    import services.market_data as md
    md._cache.clear()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "symbol": "ETHUSDT",
        "lastPrice": "2241.0",
        "priceChangePercent": "2.14",
    }
    with patch("services.market_data.httpx.get", return_value=mock_response) as mock_get:
        md.get_crypto_prices(["ethereum"])
        md.get_crypto_prices(["ethereum"])
        assert mock_get.call_count == 1, "httpx.get should only be called once (cache hit on second call)"


# --- Endpoint tests for routers/market.py ---

def test_stocks_endpoint(client):
    """Live test: AAPL,TSLA returns valid price shape from /market/stocks."""
    resp = client.get("/market/stocks?symbols=AAPL,TSLA")
    assert resp.status_code == 200
    body = resp.json()
    assert "symbols" in body
    assert "count" in body
    assert body["count"] >= 1
    item = body["symbols"][0]
    assert "symbol" in item
    assert "price" in item
    assert "change_pct" in item

def test_crypto_endpoint(client):
    """Mocked Binance: bitcoin,ethereum returns valid shape from /market/crypto."""
    import services.market_data as md
    md._cache.clear()

    def fake_httpx_get(url, params=None, timeout=None):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        symbol = (params or {}).get("symbol", "")
        if symbol == "BTCUSDT":
            mock_resp.json.return_value = {"symbol": "BTCUSDT", "lastPrice": "72839.0", "priceChangePercent": "1.05"}
        elif symbol == "ETHUSDT":
            mock_resp.json.return_value = {"symbol": "ETHUSDT", "lastPrice": "2241.0", "priceChangePercent": "2.14"}
        return mock_resp

    with patch("services.market_data.httpx.get", side_effect=fake_httpx_get):
        resp = client.get("/market/crypto?symbols=bitcoin,ethereum")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 2
    item = body["symbols"][0]
    assert "symbol" in item
    assert "display_symbol" in item
    assert "price" in item
    assert "change_pct" in item

def test_stocks_missing_symbols_param(client):
    """Missing symbols query param returns 422 validation error."""
    resp = client.get("/market/stocks")
    assert resp.status_code == 422

def test_crypto_missing_symbols_param(client):
    """Missing symbols query param returns 422 validation error."""
    resp = client.get("/market/crypto")
    assert resp.status_code == 422

def test_stocks_all_invalid(client):
    """All-invalid symbol list returns 200 with empty symbols array."""
    resp = client.get("/market/stocks?symbols=INVALIDSYMBOL99999")
    assert resp.status_code == 200
    body = resp.json()
    assert body["symbols"] == []
    assert body["count"] == 0


def test_get_crypto_prices_binance(monkeypatch):
    """get_crypto_prices calls Binance ticker/24hr and maps fields correctly."""
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "symbol": "BTCUSDT",
        "lastPrice": "70000.00",
        "priceChangePercent": "2.5",
    }
    fake_resp.raise_for_status = MagicMock()

    with patch("services.market_data.httpx.get", return_value=fake_resp):
        from services import market_data
        market_data._cache.clear()
        results = market_data.get_crypto_prices(["bitcoin"])

    assert len(results) == 1
    assert results[0]["symbol"] == "bitcoin"
    assert results[0]["display_symbol"] == "BTC"
    assert results[0]["price"] == 70000.0
    assert results[0]["change_pct"] == 2.5
