"""Mean reversion: fade overextension back toward the mean in calm/ranging markets."""
from __future__ import annotations

from decimal import Decimal

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side, StrategyFamily

from .base import Strategy


class MeanReversion(Strategy):
    family = StrategyFamily.MEAN_REVERSION
    valid_regimes = {MarketRegime.RANGING, MarketRegime.LOW_VOL}

    def evaluate(self, account: AccountState, instrument: Instrument,
                 features: dict, regime: MarketRegime) -> Signal | None:
        if not self.is_active(regime):
            return None

        price = Decimal(str(features["close"]))
        bb_upper = Decimal(str(features["bb_upper"]))
        bb_lower = Decimal(str(features["bb_lower"]))
        bb_mid = Decimal(str(features["bb_mid"]))
        rsi = Decimal(str(features.get("rsi", 50)))
        atr = Decimal(str(features["atr"]))
        opposing_news = bool(features.get("opposing_news", False))

        # Don't fade into fresh adverse news.
        if opposing_news:
            return None

        rsi_low = Decimal(str(self.params.get("rsi_low", "30")))
        rsi_high = Decimal(str(self.params.get("rsi_high", "70")))
        stop_buf = atr * Decimal(str(self.params.get("atr_stop_mult", "1.0")))

        # Oversold at lower band -> long toward mid.
        if price <= bb_lower and rsi <= rsi_low:
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.BUY, regime=regime, entry_ref=price,
                          stop_ref=price - stop_buf, tp_ref=bb_mid,
                          rationale={"setup": "mean_rev_long", "rsi": str(rsi)},
                          feature_snapshot=features)

        # Overbought at upper band -> short toward mid.
        if price >= bb_upper and rsi >= rsi_high:
            return Signal(account_id=account.id, instrument=instrument, strategy_id=self.id,
                          side=Side.SELL, regime=regime, entry_ref=price,
                          stop_ref=price + stop_buf, tp_ref=bb_mid,
                          rationale={"setup": "mean_rev_short", "rsi": str(rsi)},
                          feature_snapshot=features)
        return None
