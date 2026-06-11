"""Tests for features, regime detection, router arbitration, and the backtester."""
from __future__ import annotations

import math
from decimal import Decimal
from uuid import UUID

from pyshared.domain import AccountState, Instrument
from pyshared.enums import AssetClass, MarketRegime, Side, StrategyFamily

from trading_engine.backtest import Backtester, BacktestConfig, compute_metrics, walk_forward
from trading_engine.features import compute_features
from trading_engine.regime import detect_regime, rules_regime
from trading_engine.router import StrategyRouter


def _instrument() -> Instrument:
    return Instrument(1, "BTC/USDT", AssetClass.CRYPTO, "binance", Decimal("0.01"),
                      Decimal("0.00000001"), Decimal("1"), Decimal("10"), Decimal("5"))


def _account() -> AccountState:
    e = Decimal("1000")  # tier large enough that sizing produces qty
    return AccountState(id=UUID(int=1), equity=e, cash=e, capital_tier=3,
                        risk_pct=Decimal("0.01"), day_start_equity=e, week_start_equity=e)


def _uptrend_bars(n: int = 120) -> list[dict]:
    bars = []
    price = 100.0
    for i in range(n):
        price *= 1.004
        bars.append({"o": price * 0.999, "h": price * 1.002,
                     "l": price * 0.997, "c": price, "v": 1000 + i})
    return bars


def test_features_have_all_keys():
    feats = compute_features(_uptrend_bars())
    for key in ["close", "ema21", "ema55", "atr", "adx", "rsi", "macd_hist",
                "bb_upper", "bb_lower", "bb_mid", "range_high", "range_low", "atr_pct"]:
        assert key in feats


def test_regime_detects_uptrend():
    feats = compute_features(_uptrend_bars())
    regime = rules_regime(feats)
    assert regime in {MarketRegime.TRENDING_UP, MarketRegime.HIGH_VOL, MarketRegime.LOW_VOL}


def test_router_conflict_cancels():
    # Two opposing signals with near-equal confidence -> no trade.
    from pyshared.domain import Signal
    inst = _instrument()
    acct = _account()
    long_sig = Signal(account_id=acct.id, instrument=inst, strategy_id=UUID(int=1),
                      side=Side.BUY, regime=MarketRegime.RANGING, entry_ref=Decimal(100),
                      stop_ref=Decimal(99), confidence=Decimal(70))
    short_sig = Signal(account_id=acct.id, instrument=inst, strategy_id=UUID(int=2),
                       side=Side.SELL, regime=MarketRegime.RANGING, entry_ref=Decimal(100),
                       stop_ref=Decimal(101), confidence=Decimal(72))
    assert StrategyRouter._arbitrate([long_sig, short_sig]) is None


def test_backtest_runs_and_metrics():
    router = StrategyRouter.from_families({
        StrategyFamily.TREND: {"id": UUID(int=1), "params": {}},
    })
    cfg = BacktestConfig(starting_equity=Decimal("1000"), risk_pct=Decimal("0.01"))
    result = Backtester(_instrument(), router, cfg).run(_uptrend_bars(200))
    assert result.final_equity > 0
    metrics = compute_metrics(result.equity_curve, result.trades)
    assert "sharpe" in metrics and "max_drawdown" in metrics
    assert metrics["max_drawdown"] >= 0


def test_walk_forward_structure():
    router = StrategyRouter.from_families({StrategyFamily.TREND: {"id": UUID(int=1), "params": {}}})
    cfg = BacktestConfig(starting_equity=Decimal("1000"))
    wf = walk_forward(_uptrend_bars(400), _instrument(), router, cfg, n_windows=4)
    assert "robust" in wf and "windows" in wf
