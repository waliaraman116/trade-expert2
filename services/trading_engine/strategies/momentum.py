"""Momentum: ride short-term strength bursts confirmed by volume."""
from __future__ import annotations

from decimal import Decimal

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side, StrategyFamily

from .base import Strategy


class Momentum(Strategy):
    family = StrategyFamily.MOMENTUM
    valid_regimes = {MarketRegime.TRENDING_UP, MarketRegime.TRENDING_DOWN, MarketRegime.HIGH_VOL}

    def evaluate(self, account: AccountState, instrument: Instrument,
                 features: dict, regime: MarketRegime) -> Signal | None:
        if not self.is_active(regime):
            return None

        price = Decimal(str(features["close"]))
        atr = Decimal(str(features["atr"]))
        roc = Decimal(str(features.get("roc", 0)))            # rate of change %
        rsi = Decimal(str(features.get("rsi", 50)))
        vol_z = Decimal(str(features.get("volume_z", 0)))     # volume z-score

        roc_min = Decimal(str(self.params.get("roc_min", "0.5")))
        vol_min = Decimal(str(self.params.get("vol_z_min", "1.0")))
        atr_mult = Decimal(str(self.params.get("atr_stop_mult", "1.2")))

        if vol_z < vol_min:
            return None

        # Long momentum thrust.
        if roc > roc_min and rsi > 55 and regime is not MarketRegime.TRENDING_DOWN:
            stop = price - atr * atr_mult
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.BUY, regime=regime, entry_ref=price, stop_ref=stop,
                          tp_ref=price + atr * atr_mult * Decimal(2),
                          rationale={"setup": "momentum_long", "roc": str(roc), "vol_z": str(vol_z)},
                          feature_snapshot=features)

        # Short momentum thrust.
        if roc < -roc_min and rsi < 45 and regime is not MarketRegime.TRENDING_UP:
            stop = price + atr * atr_mult
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.SELL, regime=regime, entry_ref=price, stop_ref=stop,
                          tp_ref=price - atr * atr_mult * Decimal(2),
                          rationale={"setup": "momentum_short", "roc": str(roc), "vol_z": str(vol_z)},
                          feature_snapshot=features)
        return None
