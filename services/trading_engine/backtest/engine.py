"""Event-driven backtest engine.

Walks bars in order, generates signals through the SAME router used live, sizes via
the SAME risk sizing, simulates fills with modeled costs, and tracks an equity curve.
No look-ahead: a signal on bar i can only fill at bar i+1's open (or i's close + slip).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import Side
from pyshared.money import D, bps

from risk_manager.sizing import compute_qty  # single source of truth for size

from ..features import compute_features
from ..regime import detect_regime
from ..router import StrategyRouter


@dataclass
class BacktestConfig:
    starting_equity: Decimal = Decimal("10")
    risk_pct: Decimal = Decimal("0.005")
    slippage_bps: Decimal = Decimal("8")
    confidence_threshold: Decimal = Decimal("0.62")
    warmup: int = 60
    window: int = 120
    # simple confidence proxy in backtest (no ML): map setup quality to 0..100
    default_confidence: Decimal = Decimal("70")


@dataclass
class _OpenTrade:
    signal: Signal
    qty: Decimal
    entry: Decimal


@dataclass
class BacktestResult:
    equity_curve: list[tuple[int, Decimal]] = field(default_factory=list)
    trades: list[dict] = field(default_factory=list)
    final_equity: Decimal = Decimal(0)
    starting_equity: Decimal = Decimal(0)


class Backtester:
    def __init__(self, instrument: Instrument, router: StrategyRouter, cfg: BacktestConfig) -> None:
        self.inst = instrument
        self.router = router
        self.cfg = cfg

    def _cost(self, notional: Decimal) -> Decimal:
        fees = bps(notional, self.inst.fee_bps_taker) * Decimal(2)  # round trip
        slip = bps(notional, self.cfg.slippage_bps)
        return fees + slip

    def run(self, bars: list[dict]) -> BacktestResult:
        cfg = self.cfg
        equity = cfg.starting_equity
        account = AccountState(id=UUID(int=1), equity=equity, cash=equity, capital_tier=0,
                               risk_pct=cfg.risk_pct, day_start_equity=equity, week_start_equity=equity)
        window: deque = deque(maxlen=cfg.window)
        result = BacktestResult(starting_equity=equity)
        open_trade: _OpenTrade | None = None

        for i, bar in enumerate(bars):
            window.append(bar)
            price = D(bar["c"])

            # Manage an open trade: check stop/target against this bar's range.
            if open_trade is not None:
                exit_price = self._check_exit(open_trade, bar)
                if exit_price is not None:
                    equity, trade = self._close(account, open_trade, exit_price)
                    result.trades.append(trade)
                    open_trade = None

            if len(window) < cfg.warmup or open_trade is not None:
                result.equity_curve.append((i, equity))
                continue

            feats = compute_features(list(window), tick_size=self.inst.tick_size)
            regime = detect_regime(feats)
            signal = self.router.generate(account, self.inst, feats, regime)
            if signal is not None:
                signal.confidence = cfg.default_confidence
                account.equity = equity
                account.cash = equity
                qty = compute_qty(account, signal, realized_vol=D(feats["atr_pct"]) / Decimal(100) or Decimal("0.01"),
                                  confidence_threshold=cfg.confidence_threshold)
                notional = qty * signal.entry_ref
                if qty > 0 and notional >= self.inst.min_notional:
                    open_trade = _OpenTrade(signal=signal, qty=qty, entry=signal.entry_ref)

            result.equity_curve.append((i, equity))

        result.final_equity = equity
        return result

    @staticmethod
    def _check_exit(trade: _OpenTrade, bar: dict) -> Decimal | None:
        high, low = D(bar["h"]), D(bar["l"])
        s = trade.signal
        if s.side is Side.BUY:
            if low <= s.stop_ref:
                return s.stop_ref
            if s.tp_ref and high >= s.tp_ref:
                return s.tp_ref
        else:
            if high >= s.stop_ref:
                return s.stop_ref
            if s.tp_ref and low <= s.tp_ref:
                return s.tp_ref
        return None

    def _close(self, account: AccountState, trade: _OpenTrade, exit_price: Decimal):
        s = trade.signal
        direction = Decimal(1) if s.side is Side.BUY else Decimal(-1)
        gross = (exit_price - trade.entry) * trade.qty * direction
        notional = trade.qty * trade.entry
        cost = self._cost(notional)
        net = gross - cost
        equity = account.equity + net
        trade_rec = {
            "side": s.side.value, "entry": str(trade.entry), "exit": str(exit_price),
            "qty": str(trade.qty), "gross": str(gross), "cost": str(cost), "net": str(net),
            "equity_after": str(equity), "setup": s.rationale.get("setup"),
        }
        return equity, trade_rec
