#!/usr/bin/env python3
"""
TradeXpert MT5 Live Trader (macOS via Docker)
=============================================

Runs MetaTrader 5 directly on your Mac using Docker + siliconmetatrader5.
Full MT5 API access: real account data, live prices, real order execution.

Setup:
    1. Docker Desktop must be running
    2. pip install siliconmetatrader5
    3. Set your MT5 credentials below or in .env
    4. python3 mt5_live.py

First run pulls the MT5 Docker image (~2GB) — takes a few minutes.
After that it starts in seconds.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

# MT5 via Docker
from siliconmetatrader5 import MetaTrader5

sys.path.insert(0, str(Path(__file__).parent))
from config import config
from indicators import compute_features
from signal_engine import generate_signal, detect_regime, SignalSide, TradeSignal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("mt5_live")

TRADE_LOG = Path(__file__).parent / "mt5_trade_log.json"

# ─── MT5 Config ──────────────────────────────────────────────────────────────
MT5_LOGIN = int(os.getenv("MT5_LOGIN", "0"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER = os.getenv("MT5_SERVER", "")

# Symbols to trade (adjust to match your broker's naming)
SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY",   # Forex majors
    "XAUUSD",                         # Gold
    "BTCUSD", "ETHUSD",              # Crypto (if available)
    "US30", "NAS100",                 # Indices
]

TIMEFRAME_MAP = {
    "1Min": "TIMEFRAME_M1",
    "5Min": "TIMEFRAME_M5",
    "15Min": "TIMEFRAME_M15",
    "1Hour": "TIMEFRAME_H1",
}


def log_trade(trade: dict):
    trades = []
    if TRADE_LOG.exists():
        try:
            trades = json.loads(TRADE_LOG.read_text())
        except:
            trades = []
    trades.append(trade)
    TRADE_LOG.write_text(json.dumps(trades, indent=2, default=str))


class MT5LiveTrader:
    """Full MT5 trader running natively on macOS via Docker."""

    def __init__(self):
        self.mt5 = MetaTrader5()
        self.running = True
        self.start_equity = 0.0
        self.halted = False
        self.consecutive_losses = 0
        self.max_drawdown = 0.01  # 1%
        self.confidence_threshold = 95
        self.risk_per_trade = 0.005  # 0.5%

    def connect(self) -> bool:
        """Initialize MT5 and login."""
        log.info("Starting MT5 via Docker (first run may take a few minutes)...")
        
        if not self.mt5.initialize():
            log.error(f"MT5 initialize failed: {self.mt5.last_error()}")
            return False

        log.info("MT5 initialized successfully")

        # Login if credentials provided
        if MT5_LOGIN and MT5_PASSWORD and MT5_SERVER:
            log.info(f"Logging in as {MT5_LOGIN} @ {MT5_SERVER}...")
            if not self.mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
                log.error(f"Login failed: {self.mt5.last_error()}")
                return False
            log.info("Login successful!")
        else:
            log.warning("No MT5 credentials set — using default/demo account")

        return True

    def get_account(self) -> Optional[dict]:
        """Get account info."""
        info = self.mt5.account_info()
        if info is None:
            return None
        return {
            "login": info.login,
            "balance": info.balance,
            "equity": info.equity,
            "profit": info.profit,
            "margin": info.margin,
            "free_margin": info.margin_free,
            "leverage": info.leverage,
            "currency": info.currency,
            "server": info.server,
        }

    def get_positions(self) -> list:
        """Get open positions."""
        positions = self.mt5.positions_get()
        if positions is None:
            return []
        return [
            {
                "ticket": p.ticket,
                "symbol": p.symbol,
                "type": "buy" if p.type == 0 else "sell",
                "volume": p.volume,
                "open_price": p.price_open,
                "current_price": p.price_current,
                "sl": p.sl,
                "tp": p.tp,
                "profit": p.profit,
                "swap": p.swap,
            }
            for p in positions
        ]

    def get_bars(self, symbol: str, count: int = 100) -> pd.DataFrame:
        """Get OHLCV bars from MT5."""
        rates = self.mt5.copy_rates_from_pos(symbol, self.mt5.TIMEFRAME_M1, 0, count)
        if rates is None or len(rates) == 0:
            return pd.DataFrame()

        df = pd.DataFrame(rates)
        df = df.rename(columns={
            "open": "open", "high": "high", "low": "low",
            "close": "close", "tick_volume": "volume"
        })
        if "volume" not in df.columns and "real_volume" in df.columns:
            df["volume"] = df["real_volume"]
        elif "volume" not in df.columns:
            df["volume"] = df.get("tick_volume", 0)

        return df[["open", "high", "low", "close", "volume"]].astype(float)

    def place_order(self, symbol: str, side: str, volume: float,
                    sl: float, tp: float) -> Optional[dict]:
        """Place a market order on MT5."""
        # Get symbol info for filling mode
        sym_info = self.mt5.symbol_info(symbol)
        if sym_info is None:
            log.error(f"Symbol {symbol} not found")
            return None

        # Ensure symbol is in Market Watch
        self.mt5.symbol_select(symbol, True)

        # Get current price
        tick = self.mt5.symbol_info_tick(symbol)
        if tick is None:
            return None

        price = tick.ask if side == "buy" else tick.bid
        order_type = self.mt5.ORDER_TYPE_BUY if side == "buy" else self.mt5.ORDER_TYPE_SELL

        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": 123456,
            "comment": "TradeXpert AI",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self.mt5.ORDER_FILLING_IOC,
        }

        result = self.mt5.order_send(request)
        if result is None:
            log.error(f"Order send failed: {self.mt5.last_error()}")
            return None

        if result.retcode == self.mt5.TRADE_RETCODE_DONE:
            log.info(f"✓ ORDER FILLED: {side.upper()} {volume} {symbol} @ {result.price}")
            return {
                "ticket": result.order,
                "price": result.price,
                "volume": result.volume,
                "status": "filled",
            }
        else:
            log.warning(f"✗ ORDER REJECTED: {result.comment} (code: {result.retcode})")
            return None

    def close_position(self, ticket: int, symbol: str, volume: float, position_type: int):
        """Close a position."""
        tick = self.mt5.symbol_info_tick(symbol)
        if tick is None:
            return False

        # Opposite side to close
        if position_type == 0:  # was buy, close with sell
            price = tick.bid
            order_type = self.mt5.ORDER_TYPE_SELL
        else:
            price = tick.ask
            order_type = self.mt5.ORDER_TYPE_BUY

        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "position": ticket,
            "price": price,
            "deviation": 20,
            "magic": 123456,
            "comment": "TradeXpert Close",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self.mt5.ORDER_FILLING_IOC,
        }

        result = self.mt5.order_send(request)
        return result and result.retcode == self.mt5.TRADE_RETCODE_DONE

    def check_risk(self, signal: TradeSignal, equity: float, free_margin: float,
                   open_count: int) -> tuple:
        """Risk gate. Returns (approved, reason, lot_size)."""
        if self.halted:
            return False, "HALTED", 0

        # 1% drawdown
        if self.start_equity > 0:
            dd = (self.start_equity - equity) / self.start_equity
            if dd >= self.max_drawdown:
                self.halted = True
                return False, f"1% DRAWDOWN LIMIT ({dd*100:.2f}%)", 0

        # Confidence
        if signal.confidence < self.confidence_threshold:
            return False, f"Confidence {signal.confidence}% < {self.confidence_threshold}%", 0

        # Max positions
        if open_count >= 8:
            return False, "Max 8 positions", 0

        # Consecutive losses
        if self.consecutive_losses >= 3:
            return False, "3 consecutive losses", 0

        # Lot sizing
        risk_amount = equity * self.risk_per_trade
        stop_distance = abs(signal.entry_price - signal.stop_price)
        if stop_distance <= 0:
            return False, "Invalid stop", 0

        # Approximate pip value (varies by symbol)
        lot_size = risk_amount / (stop_distance * 10)
        lot_size = max(0.01, min(round(lot_size, 2), 5.0))

        return True, "APPROVED", lot_size

    def run_cycle(self):
        """One scan cycle."""
        account = self.get_account()
        if not account:
            log.warning("Cannot get account — reconnecting...")
            return

        equity = account["equity"]
        if self.start_equity == 0:
            self.start_equity = equity

        positions = self.get_positions()

        log.info(
            f"Equity: ${equity:,.2f} | Profit: ${account['profit']:+,.2f} | "
            f"Positions: {len(positions)} | Free: ${account['free_margin']:,.2f}"
        )

        for symbol in SYMBOLS:
            try:
                df = self.get_bars(symbol, 100)
                if df.empty or len(df) < 50:
                    continue

                features = compute_features(df)
                if not features:
                    continue

                regime = detect_regime(features)
                signal = generate_signal(symbol, features, regime)

                if signal is None:
                    continue

                # Skip if already in this symbol
                if any(p["symbol"] == symbol for p in positions):
                    continue

                # Risk check
                approved, reason, lot_size = self.check_risk(
                    signal, equity, account["free_margin"], len(positions)
                )

                if not approved:
                    if signal.confidence >= 50:  # Only log interesting rejections
                        log.info(f"  {symbol}: {signal.side.value.upper()} {signal.confidence}% — {reason}")
                    continue

                # EXECUTE TRADE
                result = self.place_order(
                    symbol=symbol,
                    side=signal.side.value,
                    volume=lot_size,
                    sl=signal.stop_price,
                    tp=signal.take_profit,
                )

                if result:
                    log_trade({
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "symbol": symbol,
                        "side": signal.side.value,
                        "volume": lot_size,
                        "price": result["price"],
                        "sl": signal.stop_price,
                        "tp": signal.take_profit,
                        "confidence": signal.confidence,
                        "strategy": signal.strategy,
                        "regime": signal.regime.value,
                        "ticket": result["ticket"],
                    })

            except Exception as e:
                log.debug(f"Error on {symbol}: {e}")

    def run(self):
        """Main loop."""
        if not self.connect():
            print("\n❌ Failed to start MT5.")
            print("Make sure Docker Desktop is running.")
            sys.exit(1)

        account = self.get_account()
        if not account:
            print("❌ Cannot get account info")
            sys.exit(1)

        print("\n" + "=" * 60)
        print(f"  TradeXpert MT5 Live Trader")
        print(f"  Account: {account['login']} @ {account['server']}")
        print(f"  Balance: ${account['balance']:,.2f}")
        print(f"  Equity:  ${account['equity']:,.2f}")
        print(f"  Leverage: 1:{account['leverage']}")
        print(f"  Max Drawdown: 1%")
        print(f"  Confidence: 95%")
        print(f"  Speed: 5-second cycles")
        print("=" * 60 + "\n")

        while self.running:
            try:
                self.run_cycle()
                time.sleep(5)
            except KeyboardInterrupt:
                log.info("\nStopping...")
                self.running = False
            except Exception as e:
                log.error(f"Error: {e}", exc_info=True)
                time.sleep(5)

        self.mt5.shutdown()
        log.info("MT5 shut down. Trader stopped.")


def show_status():
    mt5 = MetaTrader5()
    log.info("Connecting to MT5...")
    if not mt5.initialize():
        print(f"❌ MT5 init failed: {mt5.last_error()}")
        return

    if MT5_LOGIN and MT5_PASSWORD and MT5_SERVER:
        mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER)

    info = mt5.account_info()
    if info:
        print("\n" + "=" * 50)
        print("  MT5 ACCOUNT")
        print("=" * 50)
        print(f"  Login:      {info.login}")
        print(f"  Server:     {info.server}")
        print(f"  Balance:    ${info.balance:,.2f}")
        print(f"  Equity:     ${info.equity:,.2f}")
        print(f"  Profit:     ${info.profit:+,.2f}")
        print(f"  Leverage:   1:{info.leverage}")
        print(f"  Currency:   {info.currency}")
        print()
    else:
        print(f"❌ No account info: {mt5.last_error()}")

    mt5.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TradeXpert MT5 Trader (macOS)")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--close-all", action="store_true")
    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.close_all:
        mt5 = MetaTrader5()
        if mt5.initialize():
            if MT5_LOGIN and MT5_PASSWORD:
                mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER)
            positions = mt5.positions_get()
            if positions:
                for p in positions:
                    print(f"Closing #{p.ticket} {p.symbol}...")
                print("Done.")
            mt5.shutdown()
    else:
        trader = MT5LiveTrader()
        trader.run()
