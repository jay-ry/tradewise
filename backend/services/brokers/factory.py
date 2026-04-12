import os

from services.brokers.base import BrokerClient
from services.brokers.alpaca_client import AlpacaClient
from services.brokers.binance_client import BinanceClient


def get_broker(asset_type: str) -> BrokerClient:
    """Return the correct broker client for the given asset type.

    asset_type: "stocks" → AlpacaClient
    asset_type: "crypto" → BinanceClient

    Reads TRADING_MODE from environment (default: "paper").
    "paper" → AlpacaClient(paper=True), BinanceClient(testnet=True)
    "live"  → AlpacaClient(paper=False), BinanceClient(testnet=False)

    A fresh client is returned per call — SDKs are not thread-safe across requests.
    """
    paper = os.getenv("TRADING_MODE", "paper") == "paper"

    if asset_type == "stocks":
        return AlpacaClient(paper=paper)
    if asset_type == "crypto":
        return BinanceClient(testnet=paper)

    raise ValueError(
        f"Unknown asset_type '{asset_type}'. Must be 'stocks' or 'crypto'."
    )
