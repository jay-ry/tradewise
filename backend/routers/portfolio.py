from fastapi import APIRouter
from db.database import get_connection

router = APIRouter(prefix="/portfolio", tags=["portfolio"])

@router.get("")
def get_portfolio():
    conn = get_connection()
    try:
        row = conn.execute("SELECT cash FROM portfolio WHERE id = 1").fetchone()
        cash = row["cash"] if row else 10000.0
        return {
            "cash": cash,
            "holdings": [],
            "total_value": cash,
            "total_pl": 0.0,
            "win_rate": None,
        }
    finally:
        conn.close()
