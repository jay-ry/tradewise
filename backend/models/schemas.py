from pydantic import BaseModel, Field
from typing import Literal, Optional, List


class BuyRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    asset_type: Literal["stocks", "crypto"]
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)


class SellRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    asset_type: Literal["stocks", "crypto"]
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)


class BuyResponse(BaseModel):
    status: str
    symbol: str
    quantity: float
    price: float
    total_cost: float
    remaining_cash: float


class SellResponse(BaseModel):
    status: str
    symbol: str
    quantity: float
    price: float
    proceeds: float
    realized_pl: float
    remaining_cash: float


class TradeOut(BaseModel):
    id: int
    symbol: str
    asset_type: str
    action: Literal["buy", "sell"]
    quantity: float
    price: float
    total: float
    realized_pl: Optional[float]
    timestamp: str


class HoldingOut(BaseModel):
    symbol: str
    asset_type: str
    quantity: float
    avg_cost: float
    current_price: float
    unrealized_pl: float
    unrealized_pl_pct: float


class PortfolioOut(BaseModel):
    cash: float
    holdings: List[HoldingOut]
    total_value: float
    total_unrealized_pl: float
    total_realized_pl: float
    total_pl: float
    win_rate: Optional[float]
