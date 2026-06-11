"""Simple FastAPI server that exposes live trader state to the dashboard.

Runs alongside main.py to provide real-time data to the Next.js frontend.
"""
import json
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import config
from broker import AlpacaBroker

log = logging.getLogger("api")

app = FastAPI(title="TradeXpert Live API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

TRADE_LOG = Path(__file__).parent / "trade_log.json"


def get_broker():
    return AlpacaBroker(
        api_key=config.alpaca_api_key,
        secret_key=config.alpaca_secret_key,
        paper=not config.is_live,
    )


@app.get("/health")
async def health():
    return {"status": "ok", "mode": config.trading_mode}


@app.get("/api/v1/account")
async def get_account():
    """Real account data from Alpaca."""
    broker = get_broker()
    return broker.get_account()


@app.get("/api/v1/positions")
async def get_positions():
    """Real open positions from Alpaca."""
    broker = get_broker()
    return broker.get_positions()


@app.get("/api/v1/orders")
async def get_orders(limit: int = 20):
    """Recent order history."""
    broker = get_broker()
    return broker.get_recent_orders(limit=limit)


@app.get("/api/v1/trades")
async def get_trades():
    """Trade log from the bot."""
    if TRADE_LOG.exists():
        try:
            return json.loads(TRADE_LOG.read_text())
        except json.JSONDecodeError:
            return []
    return []


@app.get("/api/v1/bars/{symbol}")
async def get_bars(symbol: str, timeframe: str = "1Hour", limit: int = 100):
    """Real market bars from Alpaca."""
    broker = get_broker()
    df = broker.get_bars(symbol, timeframe, limit)
    if df.empty:
        return []
    return df.to_dict(orient="records")


@app.post("/api/v1/control/kill-switch")
async def kill_switch():
    """Emergency halt — close all positions."""
    broker = get_broker()
    broker.close_all_positions()
    return {"halted": True, "message": "All positions closed"}


@app.get("/api/v1/config")
async def get_config():
    """Current trading configuration (no secrets)."""
    return {
        "mode": config.trading_mode,
        "symbols": config.symbols,
        "timeframe": config.timeframe,
        "risk_per_trade": config.risk_per_trade,
        "max_daily_loss": config.max_daily_loss,
        "max_positions": config.max_positions,
        "confidence_threshold": config.confidence_threshold,
        "check_interval": config.check_interval,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
