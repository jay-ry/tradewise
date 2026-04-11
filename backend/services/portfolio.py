import sqlite3
from datetime import datetime, timezone

from fastapi import HTTPException

from models.schemas import BuyRequest, SellRequest
from services.market_data import get_stock_price, get_crypto_price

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
    cash = conn.execute("SELECT cash FROM portfolio WHERE id=1").fetchone()["cash"]
    rows = conn.execute("SELECT qty, avg_cost FROM holdings").fetchall()
    holdings_value = sum(r["qty"] * r["avg_cost"] for r in rows)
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
            realized,
            realized,
            0.0,
        ),
    )


# ---------------------------------------------------------------------------
# Buy
# ---------------------------------------------------------------------------

def execute_buy(conn: sqlite3.Connection, req: BuyRequest) -> dict:
    try:
        with conn:
            cash_row = conn.execute("SELECT cash FROM portfolio WHERE id=1").fetchone()
            cash = cash_row["cash"]
            cost = req.quantity * req.price

            if cost > cash:
                raise ValueError(
                    f"Insufficient cash. Required: ${cost:.2f}, Available: ${cash:.2f}"
                )

            conn.execute(
                "UPDATE portfolio SET cash = cash - ? WHERE id=1", (cost,)
            )

            holding = conn.execute(
                "SELECT qty, avg_cost FROM holdings WHERE symbol=? AND asset_type=?",
                (req.symbol, req.asset_type),
            ).fetchone()

            if holding:
                new_qty = holding["qty"] + req.quantity
                new_avg = _calc_avg_cost(holding["qty"], holding["avg_cost"], req.quantity, req.price)
                conn.execute(
                    "UPDATE holdings SET qty=?, avg_cost=? WHERE symbol=? AND asset_type=?",
                    (new_qty, new_avg, req.symbol, req.asset_type),
                )
            else:
                conn.execute(
                    "INSERT INTO holdings (symbol, asset_type, qty, avg_cost) VALUES (?, ?, ?, ?)",
                    (req.symbol, req.asset_type, req.quantity, req.price),
                )

            conn.execute(
                """INSERT INTO trades (symbol, asset_type, action, qty, price, total, timestamp)
                   VALUES (?, ?, 'buy', ?, ?, ?, ?)""",
                (
                    req.symbol,
                    req.asset_type,
                    req.quantity,
                    req.price,
                    cost,
                    datetime.now(UTC).isoformat(),
                ),
            )

            _write_pl_snapshot(conn)

            remaining_cash = conn.execute(
                "SELECT cash FROM portfolio WHERE id=1"
            ).fetchone()["cash"]

        return {
            "status": "ok",
            "symbol": req.symbol,
            "quantity": req.quantity,
            "price": req.price,
            "total_cost": cost,
            "remaining_cash": remaining_cash,
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---------------------------------------------------------------------------
# Sell
# ---------------------------------------------------------------------------

def execute_sell(conn: sqlite3.Connection, req: SellRequest) -> dict:
    try:
        with conn:
            holding = conn.execute(
                "SELECT qty, avg_cost FROM holdings WHERE symbol=? AND asset_type=?",
                (req.symbol, req.asset_type),
            ).fetchone()

            if not holding:
                raise HTTPException(
                    status_code=404,
                    detail=f"No holding found for {req.symbol}",
                )

            held_qty = holding["qty"]
            avg_cost = holding["avg_cost"]

            if req.quantity > held_qty:
                raise ValueError(
                    f"Insufficient shares. Held: {held_qty}, Requested: {req.quantity}"
                )

            realized_pl = _calc_realized_pl(req.price, avg_cost, req.quantity)
            proceeds = req.quantity * req.price
            new_qty = held_qty - req.quantity

            if new_qty == 0:
                conn.execute(
                    "DELETE FROM holdings WHERE symbol=? AND asset_type=?",
                    (req.symbol, req.asset_type),
                )
            else:
                conn.execute(
                    "UPDATE holdings SET qty=? WHERE symbol=? AND asset_type=?",
                    (new_qty, req.symbol, req.asset_type),
                )

            conn.execute(
                "UPDATE portfolio SET cash = cash + ? WHERE id=1", (proceeds,)
            )

            conn.execute(
                """INSERT INTO trades
                   (symbol, asset_type, action, qty, price, total, realized_pl, timestamp)
                   VALUES (?, ?, 'sell', ?, ?, ?, ?, ?)""",
                (
                    req.symbol,
                    req.asset_type,
                    req.quantity,
                    req.price,
                    proceeds,
                    realized_pl,
                    datetime.now(UTC).isoformat(),
                ),
            )

            _write_pl_snapshot(conn)

            remaining_cash = conn.execute(
                "SELECT cash FROM portfolio WHERE id=1"
            ).fetchone()["cash"]

        return {
            "status": "ok",
            "symbol": req.symbol,
            "quantity": req.quantity,
            "price": req.price,
            "proceeds": proceeds,
            "realized_pl": realized_pl,
            "remaining_cash": remaining_cash,
        }

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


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
        except (ValueError, Exception):
            # Price fetch failed (rate limit, network, or unknown symbol)
            # Fall back to avg_cost so the portfolio still loads
            current_price = avg_cost

        unrealized_pl = (current_price - avg_cost) * qty
        unrealized_pl_pct = ((current_price - avg_cost) / avg_cost) * 100

        holdings_out.append({
            "symbol": symbol,
            "asset_type": asset_type,
            "quantity": qty,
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
    holdings_value = sum(h["quantity"] * h["current_price"] for h in holdings_out)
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
