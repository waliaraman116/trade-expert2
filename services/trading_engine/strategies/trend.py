"""Trend-following: enter pullbacks in the direction of an established trend.

Edge thesis: persistent moves continue. Active only in trending regimes.
Stop is structure/ATR based (the strategy's invalidation level); the risk
manager turns that into a size.
"""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side, StrategyFamily

from .base import Strategy


class TrendFollowing(Strategy):
    family = StrategyFamily.TREND
    valid_regimes = {MarketRegime.TRENDING_UP, MarketRegime.TRENDING_DOWN}

    def evaluate(
        self,
        account: AccountState,
        instrument: Instrument,
        features: dict,
        regime: MarketRegime,
    ) -> Signal | None:
        if not self.is_active(regime):
            return None

        price = Decimal(str(features["close"]))
        ema21 = Decimal(str(features["ema21"]))
        ema55 = Decimal(str(features["ema55"]))
        atr = Decimal(str(features["atr"]))
        adx = Decimal(str(features.get("adx", 0)))
        macd_hist = Decimal(str(features.get("macd_hist", 0)))

        if adx < Decimal(self.params.get("adx_min", 25)):
            return None

        atr_mult = Decimal(str(self.params.get("atr_stop_mult", "1.5")))

        # Uptrend pullback to EMA21 with momentum confirmation.
        if regime is MarketRegime.TRENDING_UP and ema21 > ema55:
            near_ema = price <= ema21 * Decimal("1.003")
            if near_ema and macd_hist > 0:
                stop = price - atr * atr_mult
                return Signal(
                    account_id=account.id, instrument=instrument, strategy_id=self.id,
                    side=Side.BUY, regime=regime, entry_ref=price, stop_ref=stop,
                    tp_ref=price + atr * atr_mult * Decimal(2),
                    rationale={"setup": "uptrend_pullback_ema21", "adx": str(adx)},
                    feature_snapshot=features,
                )

        # Downtrend pullback (short).
        if regime is MarketRegime.TRENDING_DOWN and ema21 < ema55:
            near_ema = price >= ema21 * Decimal("0.997")
            if near_ema and macd_hist < 0:
                stop = price + atr * atr_mult
                return Signal(
                    account_id=account.id, instrument=instrument, strategy_id=self.id,
                    side=Side.SELL, regime=regime, entry_ref=price, stop_ref=stop,
                    tp_ref=price - atr * atr_mult * Decimal(2),
                    rationale={"setup": "downtrend_pullback_ema21", "adx": str(adx)},
                    feature_snapshot=features,
                )

        return None
