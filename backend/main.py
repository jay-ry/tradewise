import asyncio
import os
from pathlib import Path
from contextlib import asynccontextmanager
from dotenv import load_dotenv

# Load .env from project root — explicit path is CWD-independent
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from db.database import init_db
from routers import portfolio, market, trades as trades_router, ai
from routers import algo as algo_router
from routers.ws import router as ws_router, price_broadcaster
from services.algo_engine import algo_engine_loop

ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

_LIVE_REQUIRED = [
    "ALPACA_API_KEY",
    "ALPACA_API_SECRET",
    "BINANCE_API_KEY",
    "BINANCE_API_SECRET",
]


def _validate_trading_config() -> None:
    """Raise ValueError at startup if TRADING_MODE=live but live keys are missing."""
    mode = os.getenv("TRADING_MODE", "paper")
    if mode not in ("paper", "live"):
        raise ValueError(
            f"TRADING_MODE must be 'paper' or 'live', got: {mode!r}"
        )
    if mode == "live":
        missing = [k for k in _LIVE_REQUIRED if not os.getenv(k)]
        if missing:
            raise ValueError(
                f"TRADING_MODE=live requires live API keys. Missing: {', '.join(missing)}"
            )


@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_trading_config()   # fails loudly before init_db if config is invalid
    init_db()
    price_task = asyncio.create_task(price_broadcaster())
    algo_task = asyncio.create_task(algo_engine_loop())
    try:
        yield
    finally:
        for t in (price_task, algo_task):
            t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                pass

app = FastAPI(title="TradeWise API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(portfolio.router)
app.include_router(market.router)
app.include_router(trades_router.router, prefix="/trades", tags=["trades"])
app.include_router(ai.router)
app.include_router(ws_router)
app.include_router(algo_router.router)

@app.get("/")
def root():
    return {"status": "TradeWise API running"}
