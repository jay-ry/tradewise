from typing import List

from fastapi import APIRouter

from db.database import DBDep
from models.schemas import BuyRequest, SellRequest, BuyResponse, SellResponse, TradeOut
from services.portfolio import execute_buy, execute_sell

router = APIRouter()


@router.post("/buy", response_model=BuyResponse)
def buy(req: BuyRequest, db: DBDep):
    result = execute_buy(db, req)
    return BuyResponse(**result)


@router.post("/sell", response_model=SellResponse)
def sell(req: SellRequest, db: DBDep):
    result = execute_sell(db, req)
    return SellResponse(**result)


@router.get("/history", response_model=List[TradeOut])
def get_trade_history(db: DBDep):
    rows = db.execute(
        """SELECT id, symbol, asset_type, action,
                  qty AS quantity, price, total, realized_pl, timestamp, order_id
           FROM trades
           ORDER BY timestamp DESC"""
    ).fetchall()
    return [dict(r) for r in rows]
