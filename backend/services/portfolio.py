import sqlite3
from datetime import datetime, timezone

from fastapi import HTTPException

from models.schemas import BuyRequest, SellRequest
from services.market_data import get_stock_price, get_crypto_price
from services.brokers.factory import get_broker
from services.brokers.base import OrderFill
from alpaca.common.exceptions import APIError
from binance.exceptions import BinanceAPIException

UTC = timezone.utc


# ---------------------------------------------------------------------------
# Math helpers (exported for unit tests)
# ---------------------------------------------------------------------------

def _calc_avg_cost(old_qty: float, old_avg: float, new_qty: float, new_price: float) -> float:
    """Weighted average cost after a buy."""
    return (old_qty * old_avg + new_qty * new_price) / (old_qty + new_qty)


def _calc_realized_pl(sell_price: float, avg_cost: float, qty: float) -> float:
    """Realized P&L for a sell."""
    return (sell_price - avg_cost) * qty


# ---------------------------------------------------------------------------
# Internal helper: P&L snapshot
# ---------------------------------------------------------------------------

def _write_pl_snapshot(conn: sqlite3.Connection) -> None:
    # NOTE: this function is not currently called; kept for future use.
    cash = conn.execute("SELECT cash FROM portfolio WHERE id=1").fetchone()["cash"]
    rows = conn.execute("SELECT symbol, asset_type, qty, avg_cost FROM holdings").fetchall()
    # Use live market prices so the snapshot reflects actual portfolio value,
    # not book/cost value.
    holdings_value = 0.0
    unrealized_pl = 0.0
    for r in rows:
        avg_cost = r["avg_cost"]
        try:
            if r["asset_type"] == "stocks":
                current_price = get_stock_price(r["symbol"])
            else:
                current_price = get_crypto_price(r["symbol"])
        except ValueError:
            current_price = avg_cost
        holdings_value += r["qty"] * current_price
        unrealized_pl += (current_price - avg_cost) * r["qty"]
    realized = conn.execute(
        "SELECT COALESCE(SUM(realized_pl), 0) FROM trades WHERE action='sell'"
    ).fetchone()[0]
    total_value = cash + holdings_value
    conn.execute(
        """INSERT INTO pl_history
           (timestamp, total_value, cash, total_pl, realized_pl, unrealized_pl)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            datetime.now(UTC).isoformat(),
            total_value,
            cash,
            realized + unrealized_pl,
            realized,
            unrealized_pl,
        ),
    )


# ---------------------------------------------------------------------------
# Fill logging
# ---------------------------------------------------------------------------

def log_fill_to_sqlite(conn: sqlite3.Connection, fill: OrderFill, asset_type: str, action: str) -> None:
    """Write a broker fill to the local trades table for P&L charting."""
    total = fill.fill_price * fill.qty
    with conn:
        conn.execute(
            """INSERT INTO trades
               (symbol, asset_type, action, qty, price, total, timestamp, order_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                fill.symbol,
                asset_type,
                action,
                fill.qty,
                fill.fill_price,
                total,
                fill.fill_time,
                fill.order_id,
            ),
        )


# ---------------------------------------------------------------------------
# Broker error mapping
# ---------------------------------------------------------------------------

def _map_broker_error(e: Exception) -> HTTPException:
    """Map broker SDK exceptions to HTTP responses."""
    if isinstance(e, APIError):
        if e.status_code in (403, 422):
            return HTTPException(status_code=400, detail=f"Order rejected: {e}")
        return HTTPException(status_code=503, detail=f"Broker error: {e}")
    if isinstance(e, BinanceAPIException):
        client_errors = {-1121, -2010, -1013}
        if e.code in client_errors:
            return HTTPException(status_code=400, detail=f"Order rejected: {e.message}")
        return HTTPException(status_code=503, detail=f"Broker error: {e.message}")
    return HTTPException(status_code=503, detail=f"Broker error: {e}")


# ---------------------------------------------------------------------------
# Buy
# ---------------------------------------------------------------------------

def execute_buy(conn: sqlite3.Connection, req: BuyRequest) -> dict:
    broker = get_broker(req.asset_type)
    try:
        fill = broker.place_order(req.symbol, "buy", req.quantity)
    except (APIError, BinanceAPIException) as e:
        raise _map_broker_error(e)
    try:
        log_fill_to_sqlite(conn, fill, req.asset_type, "buy")
    except Exception as log_err:
        # Order was placed but could not be recorded locally.
        # Raise a 500 with the fill data so callers can surface this.
        raise HTTPException(
            status_code=500,
            detail=(
                f"Order placed (order_id={fill.order_id}) but failed to log locally: {log_err}. "
                "Please reconcile manually."
            ),
        )
    return {
        "status": "ok",
        "symbol": fill.symbol,
        "quantity": fill.qty,
        "fill_price": fill.fill_price,
        "order_id": fill.order_id,
    }


# ---------------------------------------------------------------------------
# Sell
# ---------------------------------------------------------------------------

def execute_sell(conn: sqlite3.Connection, req: SellRequest) -> dict:
    broker = get_broker(req.asset_type)
    try:
        fill = broker.place_order(req.symbol, "sell", req.quantity)
    except (APIError, BinanceAPIException) as e:
        raise _map_broker_error(e)
    try:
        log_fill_to_sqlite(conn, fill, req.asset_type, "sell")
    except Exception as log_err:
        # Order was placed but could not be recorded locally.
        # Raise a 500 with the fill data so callers can surface this.
        raise HTTPException(
            status_code=500,
            detail=(
                f"Order placed (order_id={fill.order_id}) but failed to log locally: {log_err}. "
                "Please reconcile manually."
            ),
        )
    return {
        "status": "ok",
        "symbol": fill.symbol,
        "quantity": fill.qty,
        "fill_price": fill.fill_price,
        "order_id": fill.order_id,
    }


# ---------------------------------------------------------------------------
# Portfolio summary — live unrealized P&L via market data
# ---------------------------------------------------------------------------

def get_portfolio(conn: sqlite3.Connection) -> dict:
    # 1. Cash balance
    cash_row = conn.execute("SELECT cash FROM portfolio WHERE id=1").fetchone()
    cash = cash_row["cash"] if cash_row else 10000.0

    # 2. All holdings
    rows = conn.execute(
        "SELECT symbol, asset_type, qty, avg_cost FROM holdings"
    ).fetchall()

    # 3. Build enriched holdings list with live prices
    holdings_out = []
    for row in rows:
        symbol = row["symbol"]
        asset_type = row["asset_type"]
        qty = row["qty"]
        avg_cost = row["avg_cost"]

        try:
            if asset_type == "stocks":
                current_price = get_stock_price(symbol)
            else:
                current_price = get_crypto_price(symbol)
        except ValueError:
            # Unknown symbol — fall back to avg_cost so the portfolio still loads
            current_price = avg_cost

        unrealized_pl = (current_price - avg_cost) * qty
        unrealized_pl_pct = (
            ((current_price - avg_cost) / avg_cost) * 100
            if avg_cost != 0
            else 0.0
        )

        holdings_out.append({
            "symbol": symbol,
            "asset_type": asset_type,
            "qty": qty,
            "avg_cost": avg_cost,
            "current_price": current_price,
            "unrealized_pl": unrealized_pl,
            "unrealized_pl_pct": unrealized_pl_pct,
        })

    # 4. Totals
    total_unrealized = sum(h["unrealized_pl"] for h in holdings_out)

    # 5. Realized P&L from all sell trades
    total_realized = conn.execute(
        "SELECT COALESCE(SUM(realized_pl), 0.0) FROM trades WHERE action='sell'"
    ).fetchone()[0]

    # 6. Win rate
    all_sells = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE action='sell'"
    ).fetchone()[0]
    winning_sells = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE action='sell' AND realized_pl > 0"
    ).fetchone()[0]
    win_rate = (winning_sells / all_sells) if all_sells > 0 else None

    # 7. Total value = cash + market value of all holdings
    holdings_value = sum(h["qty"] * h["current_price"] for h in holdings_out)
    total_value = cash + holdings_value

    return {
        "cash": cash,
        "holdings": holdings_out,
        "total_value": total_value,
        "total_unrealized_pl": total_unrealized,
        "total_realized_pl": total_realized,
        "total_pl": total_realized + total_unrealized,
        "win_rate": win_rate,
    }
