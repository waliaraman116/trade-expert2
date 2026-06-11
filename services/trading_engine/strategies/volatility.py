"""Volatility: trade expansion after a squeeze (low-vol contraction breaking out)."""
from __future__ import annotations

from decimal import Decimal

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side, StrategyFamily

from .base import Strategy


class Volatility(Strategy):
    family = StrategyFamily.VOLATILITY
    valid_regimes = {MarketRegime.LOW_VOL, MarketRegime.HIGH_VOL}

    def evaluate(self, account: AccountState, instrument: Instrument,
                 features: dict, regime: MarketRegime) -> Signal | None:
        if not self.is_active(regime):
            return None

        price = Decimal(str(features["close"]))
        atr = Decimal(str(features["atr"]))
        bb_width = Decimal(str(features.get("bb_width", 0)))           # current band width
        bb_width_pct = Decimal(str(features.get("bb_width_pctile", 50)))  # percentile rank
        ema21 = Decimal(str(features["ema21"]))

        squeeze_pctile = Decimal(str(self.params.get("squeeze_pctile", "20")))
        atr_mult = Decimal(str(self.params.get("atr_stop_mult", "1.5")))

        # Squeeze release: width was compressed, price now thrusting beyond mean.
        in_squeeze = bb_width_pct <= squeeze_pctile
        if not in_squeeze or bb_width <= 0:
            return None

        if price > ema21:
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.BUY, regime=regime, entry_ref=price,
                          stop_ref=price - atr * atr_mult,
                          tp_ref=price + atr * atr_mult * Decimal(2),
                          rationale={"setup": "vol_squeeze_release_long", "bb_width_pct": str(bb_width_pct)},
                          feature_snapshot=features)
        if price < ema21:
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.SELL, regime=regime, entry_ref=price,
                          stop_ref=price + atr * atr_mult,
                          tp_ref=price - atr * atr_mult * Decimal(2),
                          rationale={"setup": "vol_squeeze_release_short", "bb_width_pct": str(bb_width_pct)},
                          feature_snapshot=features)
        return None
