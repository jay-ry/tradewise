import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
load_dotenv(dotenv_path="../.env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from db.database import init_db
from routers import portfolio, market, trades as trades_router, ai

ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="TradeWise API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(portfolio.router)
app.include_router(market.router)
app.include_router(trades_router.router, prefix="/trades", tags=["trades"])
app.include_router(ai.router)

@app.get("/")
def root():
    return {"status": "TradeWise API running"}
