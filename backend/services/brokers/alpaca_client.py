import os
import time
from datetime import datetime, timezone

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce, OrderStatus

from services.brokers.base import BrokerClient, OrderFill, BrokerPortfolio, BrokerPosition

_TERMINAL_STATES = {OrderStatus.FILLED, OrderStatus.CANCELED, OrderStatus.EXPIRED, OrderStatus.REJECTED}


class AlpacaClient(BrokerClient):
    """Alpaca Paper/Live trading client.

    paper=True  → paper-api.alpaca.markets
    paper=False → api.alpaca.markets
    """

    def __init__(self, paper: bool = True):
        self._client = TradingClient(
            api_key=os.getenv("ALPACA_API_KEY", ""),
            secret_key=os.getenv("ALPACA_API_SECRET", ""),
            paper=paper,
        )

    # ------------------------------------------------------------------
    # BrokerClient interface
    # ------------------------------------------------------------------

    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill:
        """Submit a DAY market order and poll until FILLED.

        Raises TimeoutError if order does not fill within 15 seconds.
        """
        if side == "buy":
            order_side = OrderSide.BUY
        elif side == "sell":
            order_side = OrderSide.SELL
        else:
            raise ValueError(f"Invalid side '{side}'. Must be 'buy' or 'sell'.")

        req = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=order_side,
            time_in_force=TimeInForce.DAY,
        )
        submitted = self._client.submit_order(order_data=req)
        filled = self._wait_for_fill(str(submitted.id))
        return OrderFill(
            symbol=symbol,
            side=side,
            qty=float(filled.filled_qty or qty),
            fill_price=float(filled.filled_avg_price or 0.0),
            fill_time=filled.filled_at or datetime.now(timezone.utc),
            order_id=str(filled.id),
        )

    def get_portfolio(self) -> BrokerPortfolio:
        """Return account cash/buying_power and all open positions."""
        account = self._client.get_account()
        positions = self._client.get_all_positions()
        return BrokerPortfolio(
            cash=float(account.cash or 0),
            buying_power=float(account.buying_power or 0),
            positions=[
                BrokerPosition(
                    symbol=p.symbol,
                    qty=float(p.qty or 0),
                    avg_cost=float(p.avg_entry_price or 0),
                    current_price=float(p.current_price) if p.current_price else None,
                )
                for p in positions
            ],
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _wait_for_fill(self, order_id: str, max_iterations: int = 50, sleep_s: float = 0.3):
        """Poll get_order_by_id() until status == FILLED.

        50 iterations × 0.3s = 15s timeout.
        Raises RuntimeError if order reaches a terminal non-fill state (CANCELED, EXPIRED, REJECTED).
        Raises TimeoutError if order does not fill in time (e.g. outside market hours).
        """
        for _ in range(max_iterations):
            order = self._client.get_order_by_id(order_id)
            if order.status == OrderStatus.FILLED:
                return order
            if order.status in _TERMINAL_STATES:
                raise RuntimeError(
                    f"Order {order_id} ended in terminal state '{order.status}' without filling."
                )
            time.sleep(sleep_s)
        raise TimeoutError(
            f"Order {order_id} did not fill within {max_iterations * sleep_s}s. "
            "Alpaca paper trading only fills during market hours (9:30am–4pm ET)."
        )
