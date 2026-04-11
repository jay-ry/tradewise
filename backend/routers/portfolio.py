from fastapi import APIRouter, HTTPException
import sqlite3
from db.database import DBDep, _db_path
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


@router.post("/portfolio/reset")
def reset_portfolio():
    """Wipe all trades, holdings, and P&L history. Restore starting cash to $10,000."""
    try:
        with sqlite3.connect(_db_path()) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM trades")
            cursor.execute("DELETE FROM holdings")
            cursor.execute("DELETE FROM pl_history")
            cursor.execute("UPDATE portfolio SET cash = 10000.0 WHERE id = 1")
            # conn.__exit__ calls conn.commit() automatically on clean exit.
            # On exception it calls conn.rollback() — all four ops are atomic.
        return {"status": "reset", "cash": 10000.0}
    except sqlite3.Error as e:
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")
