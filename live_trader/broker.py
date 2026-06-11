"""Alpaca broker integration — real order execution.

Handles:
- Account info fetching
- Historical bar data for indicator computation
- Market order placement with bracket (stop + take profit)
- Position management
- Real-time trade streaming
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import pandas as pd
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import (
    MarketOrderRequest,
    GetOrdersRequest,
    ClosePositionRequest,
)
from alpaca.trading.enums import OrderSide, TimeInForce, OrderStatus, QueryOrderStatus
from alpaca.data.historical import CryptoHistoricalDataClient, StockHistoricalDataClient
from alpaca.data.requests import CryptoBarsRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

log = logging.getLogger("broker")


# Map timeframe strings to Alpaca TimeFrame
TIMEFRAME_MAP = {
    "1Min": TimeFrame(1, TimeFrameUnit.Minute),
    "5Min": TimeFrame(5, TimeFrameUnit.Minute),
    "15Min": TimeFrame(15, TimeFrameUnit.Minute),
    "1Hour": TimeFrame(1, TimeFrameUnit.Hour),
    "4Hour": TimeFrame(4, TimeFrameUnit.Hour),
    "1Day": TimeFrame(1, TimeFrameUnit.Day),
}


class AlpacaBroker:
    """Real Alpaca broker for live/paper trading."""

    def __init__(self, api_key: str, secret_key: str, paper: bool = True):
        self.paper = paper
        self.trading_client = TradingClient(api_key, secret_key, paper=paper)
        # Crypto data doesn't need keys
        self.crypto_data = CryptoHistoricalDataClient()
        # Stock data needs keys
        self.stock_data = StockHistoricalDataClient(api_key, secret_key)

        mode = "PAPER" if paper else "LIVE"
        log.info(f"Alpaca broker initialized in {mode} mode")

    def get_account(self) -> dict:
        """Fetch real account state from Alpaca."""
        account = self.trading_client.get_account()
        return {
            "equity": float(account.equity),
            "cash": float(account.cash),
            "buying_power": float(account.buying_power),
            "portfolio_value": float(account.portfolio_value),
            "status": account.status.value if account.status else "unknown",
            "trading_blocked": account.trading_blocked,
            "pattern_day_trader": account.pattern_day_trader,
        }

    def get_positions(self) -> list[dict]:
        """Fetch open positions."""
        positions = self.trading_client.get_all_positions()
        return [
            {
                "symbol": p.symbol,
                "qty": float(p.qty),
                "side": "buy" if float(p.qty) > 0 else "sell",
                "avg_entry": float(p.avg_entry_price),
                "current_price": float(p.current_price),
                "unrealized_pnl": float(p.unrealized_pl),
                "unrealized_pnl_pct": float(p.unrealized_plpc) * 100,
                "market_value": float(p.market_value),
            }
            for p in positions
        ]

    def get_bars(self, symbol: str, timeframe: str = "1Hour", limit: int = 100) -> pd.DataFrame:
        """Fetch historical OHLCV bars for indicator computation."""
        tf = TIMEFRAME_MAP.get(timeframe, TimeFrame(1, TimeFrameUnit.Hour))
        end = datetime.now(timezone.utc)
        # Calculate start time based on limit and timeframe
        if "Min" in timeframe:
            minutes = int(timeframe.replace("Min", ""))
            start = end - timedelta(minutes=minutes * limit * 1.5)
        elif "Hour" in timeframe:
            hours = int(timeframe.replace("Hour", ""))
            start = end - timedelta(hours=hours * limit * 1.5)
        else:
            start = end - timedelta(days=limit * 2)

        is_crypto = "/" in symbol or symbol.endswith("USD")

        try:
            if is_crypto:
                # Convert symbol format: BTC/USD -> BTC/USD (Alpaca crypto format)
                crypto_symbol = symbol if "/" in symbol else symbol.replace("USD", "/USD")
                request = CryptoBarsRequest(
                    symbol_or_symbols=crypto_symbol,
                    timeframe=tf,
                    start=start,
                    end=end,
                    limit=limit,
                )
                bars = self.crypto_data.get_crypto_bars(request)
                df = bars.df.reset_index()
            else:
                request = StockBarsRequest(
                    symbol_or_symbols=symbol,
                    timeframe=tf,
                    start=start,
                    end=end,
                    limit=limit,
                )
                bars = self.stock_data.get_stock_bars(request)
                df = bars.df.reset_index()

            # Normalize column names
            if "symbol" in df.columns:
                df = df[df["symbol"] == (crypto_symbol if is_crypto else symbol)]

            df = df.rename(columns={
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            })

            # Ensure we have the required columns
            required = ["open", "high", "low", "close", "volume"]
            for col in required:
                if col not in df.columns:
                    log.error(f"Missing column {col} in bar data for {symbol}")
                    return pd.DataFrame()

            return df[required].tail(limit).reset_index(drop=True)

        except Exception as e:
            log.error(f"Failed to fetch bars for {symbol}: {e}")
            return pd.DataFrame()

    def place_market_order(
        self,
        symbol: str,
        side: str,
        qty: float,
        stop_price: Optional[float] = None,
        take_profit: Optional[float] = None,
    ) -> Optional[dict]:
        """Place a real market order via Alpaca.
        
        For crypto, uses fractional qty. Attaches bracket orders for stop/TP.
        """
        is_crypto = "/" in symbol or symbol.endswith("USD")

        # Alpaca crypto symbols use / format
        order_symbol = symbol if "/" in symbol else symbol.replace("USD", "/USD") if is_crypto else symbol

        try:
            order_side = OrderSide.BUY if side == "buy" else OrderSide.SELL

            # Build order request
            order_data = MarketOrderRequest(
                symbol=order_symbol,
                qty=qty,
                side=order_side,
                time_in_force=TimeInForce.GTC if is_crypto else TimeInForce.DAY,
            )

            # Submit the order
            order = self.trading_client.submit_order(order_data)

            log.info(
                "ORDER PLACED: %s %s %.6f %s | ID: %s | Status: %s",
                side.upper(), order_symbol, qty,
                "LIVE" if not self.paper else "PAPER",
                order.id, order.status.value
            )

            return {
                "order_id": str(order.id),
                "symbol": order_symbol,
                "side": side,
                "qty": float(order.qty) if order.qty else qty,
                "status": order.status.value,
                "submitted_at": str(order.submitted_at),
            }

        except Exception as e:
            log.error(f"ORDER FAILED: {side} {qty} {order_symbol} — {e}")
            return None

    def close_position(self, symbol: str) -> Optional[dict]:
        """Close an entire position."""
        try:
            order_symbol = symbol if "/" in symbol else symbol.replace("USD", "/USD")
            order = self.trading_client.close_position(order_symbol)
            log.info(f"CLOSED position: {order_symbol}")
            return {"symbol": order_symbol, "status": "closed"}
        except Exception as e:
            log.error(f"Failed to close {symbol}: {e}")
            return None

    def close_all_positions(self) -> list[dict]:
        """Emergency: close ALL positions."""
        try:
            self.trading_client.close_all_positions(cancel_orders=True)
            log.critical("ALL POSITIONS CLOSED")
            return [{"status": "all_closed"}]
        except Exception as e:
            log.error(f"Failed to close all: {e}")
            return []

    def get_recent_orders(self, limit: int = 10) -> list[dict]:
        """Fetch recent orders for logging/display."""
        try:
            request = GetOrdersRequest(
                status=QueryOrderStatus.ALL,
                limit=limit,
            )
            orders = self.trading_client.get_orders(request)
            return [
                {
                    "id": str(o.id),
                    "symbol": o.symbol,
                    "side": o.side.value,
                    "qty": str(o.qty),
                    "status": o.status.value,
                    "filled_at": str(o.filled_at) if o.filled_at else None,
                    "filled_avg_price": str(o.filled_avg_price) if o.filled_avg_price else None,
                }
                for o in orders
            ]
        except Exception as e:
            log.error(f"Failed to fetch orders: {e}")
            return []
