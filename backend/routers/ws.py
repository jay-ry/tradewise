"""
WebSocket price broadcaster.

Crypto: updates every 5 seconds via Binance public REST (no rate-limit concern).
Stocks: updates every 30 seconds, only during NYSE market hours (9:30–16:00 ET Mon–Fri).
        30s × 780 polls/day ≈ 780 requests/day — within Alpaca free-tier 800/day limit.
"""
import asyncio
import json
import time
from datetime import time as dt_time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from services.market_data import get_stock_prices, get_crypto_prices

router = APIRouter()

ET = ZoneInfo("America/New_York")

STOCK_SYMBOLS = ["AAPL", "TSLA", "MSFT", "NVDA", "AMZN"]
CRYPTO_IDS = ["bitcoin", "ethereum", "solana", "binancecoin", "dogecoin"]

CRYPTO_INTERVAL = 5   # seconds — Binance public API, generous limits
STOCK_INTERVAL = 30   # seconds — ~780 polls/day during market hours

# ── Connected client registry ──────────────────────────────────────────────────

_clients: list[WebSocket] = []


def _is_market_open() -> bool:
    from datetime import datetime
    now = datetime.now(ET)
    if now.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    t = now.time()
    return dt_time(9, 30) <= t < dt_time(16, 0)


async def _broadcast(payload: dict) -> None:
    dead: list[WebSocket] = []
    for ws in list(_clients):
        try:
            await ws.send_text(json.dumps(payload))
        except Exception:
            dead.append(ws)
    for ws in dead:
        if ws in _clients:
            _clients.remove(ws)


# ── Background broadcaster ─────────────────────────────────────────────────────

async def price_broadcaster() -> None:
    """Run forever; push price snapshots to all connected WebSocket clients."""
    last_stock = 0.0
    last_crypto = 0.0

    while True:
        now = time.monotonic()
        payload: dict = {}

        # Crypto — every 5 s regardless of market hours
        if now - last_crypto >= CRYPTO_INTERVAL:
            try:
                data = await asyncio.to_thread(get_crypto_prices, CRYPTO_IDS)
                if data:
                    payload["crypto"] = data
                    last_crypto = now
            except Exception:
                pass

        # Stocks — every 30 s, market hours only
        if _is_market_open() and now - last_stock >= STOCK_INTERVAL:
            try:
                data = await asyncio.to_thread(get_stock_prices, STOCK_SYMBOLS)
                if data:
                    payload["stocks"] = data
                    last_stock = now
            except Exception:
                pass

        if payload and _clients:
            await _broadcast(payload)

        await asyncio.sleep(1)


# ── WebSocket endpoint ─────────────────────────────────────────────────────────

@router.websocket("/ws/prices")
async def prices_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    _clients.append(websocket)
    try:
        # Keep the connection alive — client sends nothing, we just push
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in _clients:
            _clients.remove(websocket)
