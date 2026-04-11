from fastapi import APIRouter
from db.database import DBDep
from models.schemas import PortfolioOut
from services.portfolio import get_portfolio

router = APIRouter()

@router.get("/portfolio", response_model=PortfolioOut)
def get_portfolio_route(db: DBDep):
    return get_portfolio(db)


@router.get("/portfolio/history")
def get_portfolio_history(db: DBDep):
    """
    Returns P&L snapshots from pl_history table.
    Returns empty list (not error) when no trades have been made yet.
    """
    rows = db.execute(
        "SELECT timestamp, total_value, total_pl FROM pl_history ORDER BY timestamp ASC"
    ).fetchall()
    return {
        "history": [
            {
                "timestamp": row["timestamp"],
                "total_value": row["total_value"],
                "total_pl": row["total_pl"],
            }
            for row in rows
        ]
    }
