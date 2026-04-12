import os
from datetime import datetime, timezone

from binance.client import Client

from services.brokers.base import BrokerClient, OrderFill, BrokerPortfolio, BrokerPosition
from services.market_data import COIN_TO_BINANCE


class BinanceClient(BrokerClient):
    """Binance Testnet/Live trading client.

    testnet=True  → testnet.binance.vision
    testnet=False → api.binance.com
    """

    def __init__(self, testnet: bool = True):
        self._client = Client(
            api_key=os.getenv("BINANCE_API_KEY", ""),
            api_secret=os.getenv("BINANCE_API_SECRET", ""),
            testnet=testnet,
        )

    # ------------------------------------------------------------------
    # BrokerClient interface
    # ------------------------------------------------------------------

    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill:
        """Submit a MARKET order and return the fill immediately.

        symbol: CoinGecko coin ID (e.g. "bitcoin") — translated to Binance pair internally.
        Raises ValueError if symbol is not in COIN_TO_BINANCE mapping.
        """
        pair = COIN_TO_BINANCE.get(symbol)
        if not pair:
            raise ValueError(
                f"Unknown symbol '{symbol}'. Must be one of: {list(COIN_TO_BINANCE.keys())}"
            )

        if side == "buy":
            binance_side = Client.SIDE_BUY
        elif side == "sell":
            binance_side = Client.SIDE_SELL
        else:
            raise ValueError(f"Invalid side '{side}'. Must be 'buy' or 'sell'.")

        response = self._client.create_order(
            symbol=pair,
            side=binance_side,
            type=Client.ORDER_TYPE_MARKET,
            quantity=qty,
            newOrderRespType="FULL",
        )

        fill_price = self._compute_fill_price(response)

        return OrderFill(
            symbol=symbol,
            side=side,
            qty=float(response["executedQty"]),
            fill_price=fill_price,
            fill_time=datetime.fromtimestamp(
                response["transactTime"] / 1000, tz=timezone.utc
            ),
            order_id=str(response["orderId"]),
        )

    def get_portfolio(self) -> BrokerPortfolio:
        """Return USDT cash balance and all non-zero crypto positions.

        Note: avg_cost is 0.0 — Binance spot does not expose cost basis.
        Phase 10 will compute avg_cost from the local trades table.
        """
        info = self._client.get_account()
        balances = info["balances"]

        usdt_balance = next(
            (float(b["free"]) for b in balances if b["asset"] == "USDT"), 0.0
        )

        positions = [
            BrokerPosition(
                symbol=b["asset"].lower(),
                qty=float(b["free"]),   # Only free balance; locked funds are committed to open orders
                avg_cost=0.0,     # Binance does not provide cost basis; Phase 10 resolves
                current_price=None,
            )
            for b in balances
            if b["asset"] != "USDT"
            and float(b["free"]) > 0
        ]

        return BrokerPortfolio(
            cash=usdt_balance,
            buying_power=usdt_balance,
            positions=positions,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_fill_price(response: dict) -> float:
        """Compute weighted average fill price from FULL response.

        Prefers fills array; falls back to cummulativeQuoteQty / executedQty.
        """
        fills = response.get("fills", [])
        if fills:
            total_cost = sum(float(f["price"]) * float(f["qty"]) for f in fills)
            total_qty = sum(float(f["qty"]) for f in fills)
            return total_cost / total_qty if total_qty > 0 else 0.0

        executed_qty = float(response.get("executedQty", 0))
        cumulative_quote = float(response.get("cummulativeQuoteQty", 0))
        return cumulative_quote / executed_qty if executed_qty > 0 else 0.0
