# backend/models/ai_models.py
from typing import Literal, Optional
from pydantic import BaseModel


class TradeTrigger(BaseModel):
    type: str = "trade"
    action: Literal["buy", "sell"]
    asset: str
    market: Literal["stocks", "crypto"]
    quantity: float
    price: float
    total: float


class Holding(BaseModel):
    symbol: str
    qty: float
    avg_cost: float
    current_price: float
    unrealized_pl: float
    unrealized_pl_pct: float = 0.0
    asset_type: str = ""


class Portfolio(BaseModel):
    cash: float
    total_value: float
    total_pl: float
    win_rate: float
    holdings: list[Holding]


class MarketItem(BaseModel):
    symbol: str
    price: float
    change_pct: float


class MarketSnapshot(BaseModel):
    stocks: list[MarketItem]
    crypto: list[MarketItem]


class MentorRequest(BaseModel):
    mode: Literal["coach", "analyst"]
    trigger: Optional[TradeTrigger] = None  # omitted in analyst mode
    portfolio: Portfolio
    market_snapshot: MarketSnapshot


class MentorResponse(BaseModel):
    response: str
