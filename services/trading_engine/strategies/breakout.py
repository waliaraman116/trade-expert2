"""Breakout: trade range expansion when price closes beyond a consolidation."""
from __future__ import annotations

from decimal import Decimal

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side, StrategyFamily

from .base import Strategy


class Breakout(Strategy):
    family = StrategyFamily.BREAKOUT
    valid_regimes = {MarketRegime.RANGING, MarketRegime.HIGH_VOL, MarketRegime.LOW_VOL}

    def evaluate(self, account: AccountState, instrument: Instrument,
                 features: dict, regime: MarketRegime) -> Signal | None:
        if not self.is_active(regime):
            return None

        price = Decimal(str(features["close"]))
        range_high = Decimal(str(features["range_high"]))   # recent N-bar high
        range_low = Decimal(str(features["range_low"]))     # recent N-bar low
        vol_z = Decimal(str(features.get("volume_z", 0)))

        vol_min = Decimal(str(self.params.get("vol_z_min", "1.5")))
        target_mult = Decimal(str(self.params.get("target_mult", "1.5")))
        range_height = range_high - range_low
        if range_height <= 0 or vol_z < vol_min:
            return None

        # Upside breakout with volume confirmation.
        if price > range_high:
            stop = range_low
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.BUY, regime=regime, entry_ref=price, stop_ref=stop,
                          tp_ref=price + range_height * target_mult,
                          rationale={"setup": "breakout_up", "range_height": str(range_height)},
                          feature_snapshot=features)

        # Downside breakdown.
        if price < range_low:
            stop = range_high
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.SELL, regime=regime, entry_ref=price, stop_ref=stop,
                          tp_ref=price - range_height * target_mult,
                          rationale={"setup": "breakout_down", "range_height": str(range_height)},
                          feature_snapshot=features)
        return None
