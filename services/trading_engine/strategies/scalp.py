"""Scalping: microstructure edge from order-book imbalance and tight spreads.

Generates many small trades; the risk manager's cost/EV gate will reject most of
these at tiny account size by design (see docs/04 & docs/08).
"""
from __future__ import annotations

from decimal import Decimal

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side, StrategyFamily

from .base import Strategy


class Scalp(Strategy):
    family = StrategyFamily.SCALP
    valid_regimes = {MarketRegime.LOW_VOL, MarketRegime.RANGING}

    def evaluate(self, account: AccountState, instrument: Instrument,
                 features: dict, regime: MarketRegime) -> Signal | None:
        if not self.is_active(regime):
            return None
        # Gate by capital tier: scalping disabled below tier 3 (cost-prohibitive).
        if account.capital_tier < int(self.params.get("min_tier", 3)):
            return None

        price = Decimal(str(features["close"]))
        imbalance = Decimal(str(features.get("ob_imbalance", 0)))   # (bid-ask)/(bid+ask)
        spread = Decimal(str(features.get("spread", 0)))
        tick = instrument.tick_size

        max_spread_ticks = Decimal(str(self.params.get("max_spread_ticks", "2")))
        imb_min = Decimal(str(self.params.get("imbalance_min", "0.35")))
        target_ticks = Decimal(str(self.params.get("target_ticks", "4")))
        stop_ticks = Decimal(str(self.params.get("stop_ticks", "3")))

        if spread > tick * max_spread_ticks:
            return None  # spread too wide -> no edge

        if imbalance >= imb_min:
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.BUY, regime=regime, entry_ref=price,
                          stop_ref=price - tick * stop_ticks,
                          tp_ref=price + tick * target_ticks,
                          rationale={"setup": "scalp_long", "imbalance": str(imbalance)},
                          feature_snapshot=features)
        if imbalance <= -imb_min:
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.SELL, regime=regime, entry_ref=price,
                          stop_ref=price + tick * stop_ticks,
                          tp_ref=price - tick * target_ticks,
                          rationale={"setup": "scalp_short", "imbalance": str(imbalance)},
                          feature_snapshot=features)
        return None
