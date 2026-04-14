import sqlite3
from datetime import datetime, timezone

from fastapi import HTTPException

from models.schemas import BuyRequest, SellRequest
from services.market_data import get_stock_price, get_crypto_price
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

def log_fill_to_sqlite(
    conn: sqlite3.Connection,
    fill: OrderFill,
    asset_type: str,
    action: str,
    source: str = "manual",
    strategy: str | None = None,
) -> None:
    """Write a broker fill to the local trades table for P&L charting."""
    total = fill.fill_price * fill.qty
    with conn:
        conn.execute(
            """INSERT INTO trades
               (symbol, asset_type, action, qty, price, total, timestamp, order_id, source, strategy)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                fill.symbol,
                asset_type,
                action,
                fill.qty,
                fill.fill_price,
                total,
                fill.fill_time,
                fill.order_id,
                source,
                strategy,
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

def execute_buy(conn: sqlite3.Connection, req: BuyRequest, source: str = "manual", strategy: str | None = None) -> dict:
    from services.brokers.factory import get_broker  # lazy import — Phase 8 creates this
    broker = get_broker(req.asset_type)
    # Normalize crypto symbol: Binance ticker ("bnb") → CoinGecko ID ("binancecoin")
    symbol = _BINANCE_TO_COINGECKO.get(req.symbol.lower(), req.symbol) if req.asset_type == "crypto" else req.symbol
    try:
        fill = broker.place_order(symbol, "buy", req.quantity)
    except (APIError, BinanceAPIException) as e:
        raise _map_broker_error(e)
    try:
        log_fill_to_sqlite(conn, fill, req.asset_type, "buy", source=source, strategy=strategy)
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

def execute_sell(conn: sqlite3.Connection, req: SellRequest, source: str = "manual", strategy: str | None = None) -> dict:
    from services.brokers.factory import get_broker  # lazy import — Phase 8 creates this
    broker = get_broker(req.asset_type)
    # Normalize crypto symbol: Binance ticker ("bnb") → CoinGecko ID ("binancecoin")
    symbol = _BINANCE_TO_COINGECKO.get(req.symbol.lower(), req.symbol) if req.asset_type == "crypto" else req.symbol
    try:
        fill = broker.place_order(symbol, "sell", req.quantity)
    except (APIError, BinanceAPIException) as e:
        raise _map_broker_error(e)
    try:
        log_fill_to_sqlite(conn, fill, req.asset_type, "sell", source=source, strategy=strategy)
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
# Binance ticker (lowercase) → CoinGecko ID mapping
# Derived by inverting market_data.COIN_DISPLAY_SYMBOLS and lowercasing keys.
# BinanceClient returns asset names as lowercase (e.g. "btc" not "BTC").
# ---------------------------------------------------------------------------
_BINANCE_TO_COINGECKO: dict[str, str] = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "sol": "solana",
    "bnb": "binancecoin",
    "doge": "dogecoin",
}


def _get_avg_cost_from_trades(conn: sqlite3.Connection, symbol: str) -> float:
    """Weighted average cost of buy fills for a crypto symbol from local trades table."""
    rows = conn.execute(
        "SELECT qty, price FROM trades WHERE symbol=? AND asset_type='crypto' AND action='buy'",
        (symbol,)
    ).fetchall()
    if not rows:
        return 0.0
    total_cost = sum(r["qty"] * r["price"] for r in rows)
    total_qty = sum(r["qty"] for r in rows)
    return total_cost / total_qty if total_qty > 0 else 0.0


# ---------------------------------------------------------------------------
# Portfolio summary — live broker state merged from Alpaca + Binance
# ---------------------------------------------------------------------------

def get_portfolio(conn: sqlite3.Connection) -> dict:
    from services.brokers.factory import get_broker  # lazy import — Phase 8 creates this
    errors = {}

    # --- Alpaca (stocks) ---
    alpaca_portfolio = None
    try:
        alpaca_portfolio = get_broker("stocks").get_portfolio()
    except Exception as e:
        errors["alpaca"] = f"Alpaca unreachable: {e}"

    # --- Binance (crypto) ---
    binance_portfolio = None
    try:
        binance_portfolio = get_broker("crypto").get_portfolio()
    except Exception as e:
        errors["binance"] = f"Binance unreachable: {e}"

    # --- Cash: sum of buying_power from both brokers ---
    cash = 0.0
    if alpaca_portfolio is not None:
        cash += float(alpaca_portfolio.buying_power)
    if binance_portfolio is not None:
        cash += float(binance_portfolio.buying_power)

    # --- Holdings ---
    holdings_out = []

    # Stock positions from Alpaca (BrokerPosition dataclass attributes)
    if alpaca_portfolio is not None:
        for p in alpaca_portfolio.positions:
            avg_cost = float(p.avg_cost or 0.0)
            current_price = float(p.current_price or avg_cost)
            if avg_cost > 0:
                unrealized_pl = (current_price - avg_cost) * float(p.qty)
                unrealized_pl_pct = ((current_price - avg_cost) / avg_cost) * 100
            else:
                unrealized_pl = 0.0
                unrealized_pl_pct = 0.0
            holdings_out.append({
                "symbol": p.symbol,
                "asset_type": "stocks",
                "qty": float(p.qty),
                "avg_cost": avg_cost,
                "current_price": current_price,
                "unrealized_pl": unrealized_pl,
                "unrealized_pl_pct": unrealized_pl_pct,
            })

    # Crypto positions from Binance (BrokerPosition dataclass attributes)
    # BinanceClient returns lowercase symbols (e.g. "btc", "eth").
    # Only include positions the user actually bought through TradeWise (has a buy
    # record in the local trades table). This filters out Binance Testnet pre-loaded
    # balances and unsupported coins that can't be priced.
    if binance_portfolio is not None:
        for p in binance_portfolio.positions:
            ticker = p.symbol  # lowercase, e.g. "btc"
            coingecko_id = _BINANCE_TO_COINGECKO.get(ticker)
            if coingecko_id is None:
                continue  # unsupported coin — skip
            has_local_trades = conn.execute(
                "SELECT 1 FROM trades WHERE symbol=? AND asset_type='crypto' AND action='buy' LIMIT 1",
                (ticker,)
            ).fetchone()
            if not has_local_trades:
                continue  # never bought through TradeWise — skip testnet pre-loaded balance
            qty = float(p.qty)

            # Resolve avg_cost from local trades table (Binance doesn't provide cost basis)
            avg_cost = float(p.avg_cost or 0.0)
            if avg_cost == 0.0:
                avg_cost = _get_avg_cost_from_trades(conn, ticker)

            # Resolve current_price via market_data (Binance account has no price)
            current_price = float(p.current_price or 0.0) if p.current_price is not None else 0.0
            if current_price == 0.0 and coingecko_id:
                try:
                    current_price = get_crypto_price(coingecko_id)
                except Exception:
                    current_price = avg_cost  # fallback to avg_cost

            # Compute unrealized P&L
            if avg_cost > 0:
                unrealized_pl = (current_price - avg_cost) * qty
                unrealized_pl_pct = ((current_price - avg_cost) / avg_cost) * 100
            else:
                unrealized_pl = 0.0
                unrealized_pl_pct = 0.0

            holdings_out.append({
                "symbol": ticker,
                "asset_type": "crypto",
                "qty": qty,
                "avg_cost": avg_cost,
                "current_price": current_price,
                "unrealized_pl": unrealized_pl,
                "unrealized_pl_pct": unrealized_pl_pct,
            })

    # --- Totals ---
    total_unrealized = sum(h["unrealized_pl"] for h in holdings_out)
    holdings_value = sum(h["qty"] * h["current_price"] for h in holdings_out)
    total_value = cash + holdings_value

    # --- Realized P&L + win rate from local trades table (unchanged) ---
    total_realized = conn.execute(
        "SELECT COALESCE(SUM(realized_pl), 0.0) FROM trades WHERE action='sell'"
    ).fetchone()[0]

    all_sells = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE action='sell'"
    ).fetchone()[0]
    winning_sells = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE action='sell' AND realized_pl > 0"
    ).fetchone()[0]
    win_rate = (winning_sells / all_sells) if all_sells > 0 else None

    result = {
        "cash": cash,
        "holdings": holdings_out,
        "total_value": total_value,
        "total_unrealized_pl": total_unrealized,
        "total_realized_pl": total_realized,
        "total_pl": total_realized + total_unrealized,
        "win_rate": win_rate,
    }
    if errors:
        result["errors"] = errors
    return result
