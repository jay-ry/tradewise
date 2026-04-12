from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class OrderFill:
    """Returned by BrokerClient.place_order() after a confirmed fill."""
    symbol: str        # As passed in (CoinGecko ID or stock ticker)
    side: str          # "buy" | "sell"
    qty: float
    fill_price: float
    fill_time: datetime
    order_id: str


@dataclass
class BrokerPosition:
    """A single position held at the broker."""
    symbol: str
    qty: float
    avg_cost: float    # 0.0 for BinanceClient — Phase 10 resolves from trades table
    current_price: Optional[float]


@dataclass
class BrokerPortfolio:
    """Snapshot of broker account state."""
    cash: float
    buying_power: float
    positions: list[BrokerPosition]


class BrokerClient(ABC):
    """Abstract base class for all broker integrations.

    Subclasses MUST implement both abstract methods.
    """

    @abstractmethod
    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill:
        """Submit a market order and wait for the fill. Returns confirmed fill details."""
        ...

    @abstractmethod
    def get_portfolio(self) -> BrokerPortfolio:
        """Return current account cash balance and all open positions."""
        ...
