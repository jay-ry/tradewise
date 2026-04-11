from fastapi import APIRouter
from db.database import DBDep
from models.schemas import PortfolioOut
from services.portfolio import get_portfolio

router = APIRouter()

@router.get("/portfolio", response_model=PortfolioOut)
def get_portfolio_route(db: DBDep):
    return get_portfolio(db)
