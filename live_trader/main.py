#!/usr/bin/env python3
"""
TradeXpert Live Trading Engine
==============================

Autonomous AI trading bot that:
1. Connects to Alpaca (paper or live)
2. Fetches real-time market data
3. Computes technical indicators
4. Generates signals with confidence scoring
5. Enforces strict risk management
6. Executes real trades

Usage:
    python main.py              # Run with .env config
    python main.py --status     # Show account status
    python main.py --close-all  # Emergency close all positions

⚠️ WARNING: This places REAL orders when TRADING_MODE=live.
"""
from __future__ import annotations

import asyncio
import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config import config
from broker import AlpacaBroker
from indicators import compute_features
from signal_engine import generate_signal, detect_regime, SignalSide
from risk_manager import RiskManager

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("tradexpert")

# Trade log file
TRADE_LOG = Path(__file__).parent / "trade_log.json"


def log_trade(trade: dict):
    """Persist trade to JSON file for audit trail."""
    trades = []
    if TRADE_LOG.exists():
        try:
            trades = json.loads(TRADE_LOG.read_text())
        except (json.JSONDecodeError, FileNotFoundError):
            trades = []
    trades.append(trade)
    TRADE_LOG.write_text(json.dumps(trades, indent=2, default=str))


class LiveTrader:
    """Main trading orchestrator."""

    def __init__(self):
        # Validate config
        errors = config.validate()
        if errors:
            for e in errors:
                log.error(f"Config error: {e}")
            sys.exit(1)

        # Initialize broker
        self.broker = AlpacaBroker(
            api_key=config.alpaca_api_key,
            secret_key=config.alpaca_secret_key,
            paper=not config.is_live,
        )

        # Initialize risk manager
        self.risk_mgr = RiskManager(
            risk_per_trade=config.risk_per_trade,
            max_daily_loss=config.max_daily_loss,
            max_positions=config.max_positions,
            confidence_threshold=config.confidence_threshold,
        )

        self.running = True

    def print_banner(self):
        """Show startup banner with config."""
        mode = "🔴 LIVE" if config.is_live else "🟢 PAPER"
        print("\n" + "=" * 60)
        print(f"  TradeXpert Live Trading Engine — HIGH SPEED MODE")
        print(f"  Mode: {mode}")
        print(f"  Starting Balance: $100,000")
        print(f"  Symbols: {', '.join(config.symbols)}")
        print(f"  Timeframe: {config.timeframe}")
        print(f"  Risk/Trade: {config.risk_per_trade*100:.1f}% (${config.starting_balance * config.risk_per_trade:,.0f})")
        print(f"  Max Daily Loss: {config.max_daily_loss*100:.1f}% (${config.starting_balance * config.max_daily_loss:,.0f})")
        print(f"  Max Positions: {config.max_positions}")
        print(f"  Confidence Gate: {config.confidence_threshold}%")
        print(f"  Check Interval: {config.check_interval}s")
        print("=" * 60 + "\n")

        if config.is_live:
            print("⚠️  LIVE TRADING ENABLED — $100K REAL CAPITAL ⚠️")
            print("Press Ctrl+C at any time to stop.\n")

    def sync_account(self):
        """Sync account state from broker."""
        try:
            account = self.broker.get_account()
            positions = self.broker.get_positions()

            self.risk_mgr.update_account(
                equity=account["equity"],
                cash=account["cash"],
                positions=len(positions),
            )

            return account, positions
        except Exception as e:
            log.error(f"Failed to sync account: {e}")
            return None, None

    def check_stop_losses(self, positions: list[dict]):
        """Check if any positions need to be closed based on trailing stop logic."""
        for pos in positions:
            pnl_pct = pos.get("unrealized_pnl_pct", 0)
            # Emergency close if loss exceeds 5% on any single position
            if pnl_pct < -5.0:
                log.warning(
                    "EMERGENCY CLOSE: %s at %.1f%% loss",
                    pos["symbol"], pnl_pct
                )
                self.broker.close_position(pos["symbol"])
                self.risk_mgr.record_trade_result(pos.get("unrealized_pnl", 0))

    def evaluate_symbol(self, symbol: str) -> Optional[dict]:
        """Fetch data, compute indicators, generate signal for one symbol."""
        log.info(f"Analyzing {symbol}...")

        # Fetch bars
        df = self.broker.get_bars(symbol, config.timeframe, limit=100)
        if df.empty or len(df) < 50:
            log.warning(f"Insufficient data for {symbol} ({len(df)} bars)")
            return None

        # Compute features
        features = compute_features(df)
        if not features:
            log.warning(f"Feature computation failed for {symbol}")
            return None

        # Detect regime
        regime = detect_regime(features)

        # Generate signal
        signal = generate_signal(symbol, features, regime)
        if signal is None:
            log.info(f"  {symbol}: No signal generated")
            return None

        log.info(
            f"  {symbol}: {signal.side.value.upper()} signal | "
            f"Confidence: {signal.confidence}% | Strategy: {signal.strategy} | "
            f"Regime: {regime.value}"
        )

        return {
            "signal": signal,
            "features": features,
            "regime": regime,
        }

    def execute_signal(self, signal, risk_decision) -> Optional[dict]:
        """Execute an approved signal."""
        if signal.side == SignalSide.NONE:
            return None

        side = signal.side.value  # "buy" or "sell"
        qty = risk_decision.position_size

        # Round qty appropriately
        if signal.entry_price > 1000:
            # High-price assets (BTC): use many decimals
            qty = round(qty, 6)
        elif signal.entry_price > 10:
            qty = round(qty, 4)
        else:
            qty = round(qty, 2)

        if qty <= 0:
            log.warning("Qty rounded to 0, skipping")
            return None

        # Place the order
        result = self.broker.place_market_order(
            symbol=signal.symbol,
            side=side,
            qty=qty,
            stop_price=signal.stop_price,
            take_profit=signal.take_profit,
        )

        if result:
            trade_record = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "symbol": signal.symbol,
                "side": side,
                "qty": qty,
                "entry_price": signal.entry_price,
                "stop_price": signal.stop_price,
                "take_profit": signal.take_profit,
                "confidence": signal.confidence,
                "strategy": signal.strategy,
                "regime": signal.regime.value,
                "rationale": signal.rationale,
                "risk_dollars": risk_decision.risk_dollars,
                "order_id": result.get("order_id"),
                "status": result.get("status"),
                "mode": "live" if config.is_live else "paper",
            }
            log_trade(trade_record)
            return trade_record

        return None

    def run_cycle(self):
        """Run one complete trading cycle."""
        # 1. Sync account
        account, positions = self.sync_account()
        if account is None:
            return

        log.info(
            f"Account: ${account['equity']:.2f} equity | "
            f"${account['cash']:.2f} cash | "
            f"{len(positions or [])} positions"
        )

        # 2. Check existing positions for stop management
        if positions:
            self.check_stop_losses(positions)

        # 3. Check each symbol for signals
        for symbol in config.symbols:
            try:
                result = self.evaluate_symbol(symbol)
                if result is None:
                    continue

                signal = result["signal"]

                # Skip if we already have a position in this symbol
                if positions:
                    existing = [p for p in positions if p["symbol"].replace("/", "") == symbol.replace("/", "")]
                    if existing:
                        log.info(f"  Already have position in {symbol}, skipping")
                        continue

                # 4. Risk gate
                decision = self.risk_mgr.evaluate(signal)

                if not decision.approved:
                    log.info(f"  REJECTED: {decision.reason}")
                    continue

                # 5. Execute
                trade = self.execute_signal(signal, decision)
                if trade:
                    log.info(
                        f"  ✓ TRADE EXECUTED: {trade['side'].upper()} "
                        f"{trade['qty']} {trade['symbol']} @ ${trade['entry_price']:.2f}"
                    )

            except Exception as e:
                log.error(f"Error processing {symbol}: {e}", exc_info=True)

    def run(self):
        """Main trading loop."""
        self.print_banner()

        # Initial account sync
        account, _ = self.sync_account()
        if account:
            log.info(f"Connected! Account equity: ${account['equity']:.2f}")
        else:
            log.error("Failed to connect to Alpaca. Check your API keys.")
            sys.exit(1)

        log.info("Starting trading loop...\n")

        while self.running:
            try:
                self.run_cycle()

                # Wait for next cycle
                log.info(f"Next check in {config.check_interval}s...\n")
                time.sleep(config.check_interval)

            except KeyboardInterrupt:
                log.info("\nShutting down gracefully...")
                self.running = False
            except Exception as e:
                log.error(f"Cycle error: {e}", exc_info=True)
                time.sleep(10)  # Back off on error

        log.info("Trader stopped.")


def show_status():
    """Show current account status and positions."""
    broker = AlpacaBroker(
        api_key=config.alpaca_api_key,
        secret_key=config.alpaca_secret_key,
        paper=not config.is_live,
    )
    account = broker.get_account()
    positions = broker.get_positions()
    orders = broker.get_recent_orders(limit=5)

    print("\n" + "=" * 50)
    print("  ACCOUNT STATUS")
    print("=" * 50)
    print(f"  Equity:        ${account['equity']:.2f}")
    print(f"  Cash:          ${account['cash']:.2f}")
    print(f"  Buying Power:  ${account['buying_power']:.2f}")
    print(f"  Status:        {account['status']}")
    print(f"  Mode:          {'LIVE' if config.is_live else 'PAPER'}")

    if positions:
        print(f"\n  OPEN POSITIONS ({len(positions)})")
        print("  " + "-" * 48)
        for p in positions:
            print(
                f"  {p['symbol']:10s} | {p['side']:4s} | "
                f"Qty: {p['qty']:.6f} | "
                f"P&L: ${p['unrealized_pnl']:.2f} ({p['unrealized_pnl_pct']:.1f}%)"
            )
    else:
        print("\n  No open positions")

    if orders:
        print(f"\n  RECENT ORDERS")
        print("  " + "-" * 48)
        for o in orders:
            print(f"  {o['symbol']:10s} | {o['side']:4s} | Qty: {o['qty']} | Status: {o['status']}")

    print()


def emergency_close():
    """Close all positions immediately."""
    broker = AlpacaBroker(
        api_key=config.alpaca_api_key,
        secret_key=config.alpaca_secret_key,
        paper=not config.is_live,
    )
    print("\n⚠️  CLOSING ALL POSITIONS...")
    broker.close_all_positions()
    print("Done. All positions closed.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TradeXpert Live Trader")
    parser.add_argument("--status", action="store_true", help="Show account status")
    parser.add_argument("--close-all", action="store_true", help="Emergency close all")
    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.close_all:
        emergency_close()
    else:
        trader = LiveTrader()
        trader.run()
