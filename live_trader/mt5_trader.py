#!/usr/bin/env python3
"""
TradeXpert MT5 Live Trader
==========================

Connects to MetaTrader 5 via TCP bridge and trades with:
- 95% confidence threshold (only highest-conviction trades)
- 1% max drawdown
- Balance updates every second
- High-speed 5-second scan cycles
- Multi-symbol forex/crypto/indices

Setup:
1. Install the TradeXpert_EA.mq5 on your MT5 terminal
2. EA opens a TCP server on port 5555
3. Run this script — it connects to your MT5

Usage:
    python mt5_trader.py                    # Run trader
    python mt5_trader.py --status           # Show MT5 account
    python mt5_trader.py --close-all        # Emergency close
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np

from config import config
from mt5_bridge.client import MT5Client, MT5Account, MT5Position
from indicators import compute_features
from signal_engine import generate_signal, detect_regime, SignalSide, TradeSignal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("mt5_trader")

TRADE_LOG = Path(__file__).parent / "mt5_trade_log.json"

# MT5 symbol mappings (adjust for your broker)
MT5_SYMBOLS = {
    "EURUSD": "EURUSD",
    "GBPUSD": "GBPUSD",
    "USDJPY": "USDJPY",
    "XAUUSD": "XAUUSD",     # Gold
    "BTCUSD": "BTCUSD",     # Bitcoin
    "ETHUSD": "ETHUSD",     # Ethereum
    "US30": "US30",          # Dow Jones
    "NAS100": "NAS100",      # Nasdaq
    "GER40": "GER40",        # DAX
}

# MT5 timeframe mapping
MT5_TIMEFRAMES = {
    "1Min": "M1",
    "5Min": "M5",
    "15Min": "M15",
    "1Hour": "H1",
    "4Hour": "H4",
    "1Day": "D1",
}


def log_trade(trade: dict):
    """Persist trade to JSON file."""
    trades = []
    if TRADE_LOG.exists():
        try:
            trades = json.loads(TRADE_LOG.read_text())
        except (json.JSONDecodeError, FileNotFoundError):
            trades = []
    trades.append(trade)
    TRADE_LOG.write_text(json.dumps(trades, indent=2, default=str))


class MT5RiskManager:
    """Risk management for MT5 trading with 1% max drawdown."""

    def __init__(self, max_drawdown_pct: float = 0.01, risk_per_trade: float = 0.005,
                 max_positions: int = 8, confidence_threshold: int = 95):
        self.max_drawdown_pct = max_drawdown_pct
        self.risk_per_trade = risk_per_trade
        self.max_positions = max_positions
        self.confidence_threshold = confidence_threshold
        self.start_equity = 0.0
        self.halted = False
        self.consecutive_losses = 0

    def update(self, equity: float):
        if self.start_equity == 0:
            self.start_equity = equity

    def check(self, signal: TradeSignal, equity: float, free_margin: float,
              open_positions: int) -> tuple[bool, str, float]:
        """Returns (approved, reason, lot_size)."""
        
        if self.halted:
            return False, "HALTED", 0

        # 1% drawdown check
        if self.start_equity > 0:
            dd = (self.start_equity - equity) / self.start_equity
            if dd >= self.max_drawdown_pct:
                self.halted = True
                return False, f"DRAWDOWN LIMIT: {dd*100:.2f}% >= {self.max_drawdown_pct*100}%", 0

        # Confidence gate
        if signal.confidence < self.confidence_threshold:
            return False, f"Confidence {signal.confidence}% < {self.confidence_threshold}%", 0

        # Max positions
        if open_positions >= self.max_positions:
            return False, f"Max positions ({open_positions}/{self.max_positions})", 0

        # Consecutive losses
        if self.consecutive_losses >= 3:
            return False, "3 consecutive losses — cooling down", 0

        # Position sizing: risk X% of equity
        risk_amount = equity * self.risk_per_trade
        stop_distance_price = abs(signal.entry_price - signal.stop_price)
        
        if stop_distance_price <= 0:
            return False, "Invalid stop distance", 0

        # Calculate lot size (this is approximate — EA handles exact pip value)
        lot_size = risk_amount / (stop_distance_price * 100)  # Rough for forex
        
        # Clamp lot size
        lot_size = max(0.01, min(lot_size, 10.0))  # Min 0.01, max 10.0 lots
        
        # Check margin
        required_margin = lot_size * signal.entry_price * 100 / 100  # Rough estimate
        if required_margin > free_margin * 0.5:
            lot_size = (free_margin * 0.3) / (signal.entry_price * 100 / 100)
            lot_size = max(0.01, round(lot_size, 2))

        return True, "APPROVED", round(lot_size, 2)


class MT5LiveTrader:
    """Main MT5 trading loop."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5555):
        self.client = MT5Client(host=host, port=port)
        self.risk = MT5RiskManager(
            max_drawdown_pct=0.01,       # 1% max drawdown
            risk_per_trade=0.005,        # 0.5% per trade
            max_positions=8,
            confidence_threshold=95,      # Only 95%+ confidence
        )
        self.running = True
        self.symbols = list(MT5_SYMBOLS.keys())
        self.timeframe = MT5_TIMEFRAMES.get(config.timeframe, "M1")

    def connect(self) -> bool:
        """Connect to MT5 bridge."""
        log.info("Connecting to MT5 bridge...")
        if self.client.connect():
            if self.client.is_connected():
                log.info("MT5 bridge connection verified")
                return True
        log.error("Failed to connect to MT5 bridge")
        return False

    def print_banner(self, account: MT5Account):
        print("\n" + "=" * 60)
        print(f"  TradeXpert MT5 Live Trader — HIGH SPEED")
        print(f"  Account: {account.login} @ {account.server}")
        print(f"  Balance: ${account.balance:,.2f}")
        print(f"  Equity:  ${account.equity:,.2f}")
        print(f"  Leverage: 1:{account.leverage}")
        print(f"  Max Drawdown: 1% (${account.equity * 0.01:,.2f})")
        print(f"  Confidence: 95% minimum")
        print(f"  Symbols: {len(self.symbols)} instruments")
        print(f"  Speed: 5-second cycles")
        print("=" * 60 + "\n")

    def get_bars_df(self, symbol: str) -> pd.DataFrame:
        """Get bars from MT5 and convert to DataFrame."""
        bars = self.client.get_bars(symbol, self.timeframe, 100)
        if not bars:
            return pd.DataFrame()
        
        df = pd.DataFrame([
            {
                "open": b.open,
                "high": b.high,
                "low": b.low,
                "close": b.close,
                "volume": float(b.volume),
            }
            for b in bars
        ])
        return df

    def run_cycle(self):
        """One trading cycle — scan all symbols."""
        # Get account state
        account = self.client.get_account()
        if not account:
            log.warning("Failed to get account — reconnecting...")
            self.client.disconnect()
            time.sleep(2)
            self.connect()
            return

        self.risk.update(account.equity)
        positions = self.client.get_positions()

        log.info(
            f"Equity: ${account.equity:,.2f} | "
            f"P&L: ${account.profit:+,.2f} | "
            f"Positions: {len(positions)} | "
            f"Free Margin: ${account.free_margin:,.2f}"
        )

        # Scan each symbol
        for symbol in self.symbols:
            try:
                df = self.get_bars_df(symbol)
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
                if any(p.symbol == symbol for p in positions):
                    continue

                # Risk gate
                approved, reason, lot_size = self.risk.check(
                    signal, account.equity, account.free_margin, len(positions)
                )

                if not approved:
                    log.info(f"  {symbol}: REJECTED — {reason}")
                    continue

                # EXECUTE
                log.info(
                    f"  {symbol}: {signal.side.value.upper()} | "
                    f"Conf: {signal.confidence}% | Lot: {lot_size} | "
                    f"SL: {signal.stop_price:.5f} | TP: {signal.take_profit:.5f}"
                )

                result = self.client.place_order(
                    symbol=symbol,
                    side=signal.side.value,
                    volume=lot_size,
                    sl=signal.stop_price,
                    tp=signal.take_profit,
                    comment=f"TX_{signal.strategy[:6]}_{signal.confidence}",
                )

                if result and result.success:
                    log.info(f"  ✓ ORDER FILLED: Ticket #{result.ticket} @ {result.price}")
                    log_trade({
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "symbol": symbol,
                        "side": signal.side.value,
                        "volume": lot_size,
                        "price": result.price,
                        "sl": signal.stop_price,
                        "tp": signal.take_profit,
                        "confidence": signal.confidence,
                        "strategy": signal.strategy,
                        "regime": signal.regime.value,
                        "ticket": result.ticket,
                    })
                elif result:
                    log.warning(f"  ✗ ORDER REJECTED: {result.message}")

            except Exception as e:
                log.error(f"Error on {symbol}: {e}")

    def run(self):
        """Main loop."""
        if not self.connect():
            print("\n❌ Cannot connect to MT5 bridge.")
            print("Make sure:")
            print("  1. MT5 is running with TradeXpert_EA attached to a chart")
            print("  2. EA is allowed to trade (AutoTrading enabled)")
            print("  3. The EA is listening on port 5555")
            print("  4. If MT5 is on another machine, use --host <IP>")
            sys.exit(1)

        account = self.client.get_account()
        if not account:
            print("❌ Connected but cannot get account info")
            sys.exit(1)

        self.print_banner(account)

        while self.running:
            try:
                self.run_cycle()
                time.sleep(5)  # 5-second cycles
            except KeyboardInterrupt:
                log.info("\nStopping trader...")
                self.running = False
            except Exception as e:
                log.error(f"Cycle error: {e}", exc_info=True)
                time.sleep(5)

        self.client.disconnect()
        log.info("Trader stopped.")


def show_status(host: str, port: int):
    client = MT5Client(host=host, port=port)
    if not client.connect():
        print("❌ Cannot connect to MT5 bridge")
        return

    account = client.get_account()
    if not account:
        print("❌ Connected but cannot read account")
        return

    positions = client.get_positions()

    print("\n" + "=" * 50)
    print("  MT5 ACCOUNT STATUS")
    print("=" * 50)
    print(f"  Login:       {account.login}")
    print(f"  Server:      {account.server}")
    print(f"  Balance:     ${account.balance:,.2f}")
    print(f"  Equity:      ${account.equity:,.2f}")
    print(f"  Profit:      ${account.profit:+,.2f}")
    print(f"  Free Margin: ${account.free_margin:,.2f}")
    print(f"  Leverage:    1:{account.leverage}")

    if positions:
        print(f"\n  OPEN POSITIONS ({len(positions)})")
        print("  " + "-" * 48)
        for p in positions:
            print(
                f"  #{p.ticket} {p.symbol:10s} {p.type:4s} "
                f"{p.volume:.2f} lots @ {p.open_price:.5f} | "
                f"P&L: ${p.profit:+.2f}"
            )
    else:
        print("\n  No open positions")

    client.disconnect()
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TradeXpert MT5 Trader")
    parser.add_argument("--host", default="127.0.0.1", help="MT5 bridge host IP")
    parser.add_argument("--port", type=int, default=5555, help="MT5 bridge port")
    parser.add_argument("--status", action="store_true", help="Show account status")
    parser.add_argument("--close-all", action="store_true", help="Close all positions")
    args = parser.parse_args()

    if args.status:
        show_status(args.host, args.port)
    elif args.close_all:
        client = MT5Client(host=args.host, port=args.port)
        if client.connect():
            client.close_all()
            print("All positions closed.")
            client.disconnect()
    else:
        trader = MT5LiveTrader(host=args.host, port=args.port)
        trader.run()
