from fastapi import APIRouter
from db.database import DBDep

router = APIRouter(prefix="/algo", tags=["algo"])

@router.post("/toggle")
def toggle_algo(db: DBDep):
    row = db.execute("SELECT enabled FROM algo_config WHERE id=1").fetchone()
    current = bool(row["enabled"]) if row else False
    new_state = not current
    with db:
        db.execute(
            "UPDATE algo_config SET enabled=? WHERE id=1",
            (1 if new_state else 0,)
        )
    return {"enabled": new_state}

@router.get("/status")
def algo_status(db: DBDep):
    row = db.execute(
        "SELECT enabled, last_action, last_action_at FROM algo_config WHERE id=1"
    ).fetchone()
    if not row:
        return {"enabled": False, "last_action": None, "last_action_at": None}
    return {
        "enabled": bool(row["enabled"]),
        "last_action": row["last_action"],
        "last_action_at": row["last_action_at"],
    }

@router.get("/trades")
def get_algo_trades(db: DBDep):
    """Return trades placed by the algo engine, newest first."""
    rows = db.execute(
        """SELECT id, symbol, asset_type, action,
                  qty AS quantity, price, total, timestamp, strategy
           FROM trades
           WHERE source = 'algo'
           ORDER BY timestamp DESC
           LIMIT 200"""
    ).fetchall()
    return [dict(r) for r in rows]
