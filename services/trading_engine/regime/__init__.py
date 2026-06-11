"""Market regime detection: rules baseline + (pluggable) ML overlay.

Outputs a regime probability vector. On rules/ML disagreement, the blend favors
the more conservative regime (see docs/04-trading-engine.md).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Callable, Optional

from pyshared.enums import MarketRegime

# Conservatism ordering: higher index = more defensive.
_CONSERVATISM = {
    MarketRegime.TRENDING_UP: 1,
    MarketRegime.TRENDING_DOWN: 1,
    MarketRegime.RANGING: 2,
    MarketRegime.LOW_VOL: 2,
    MarketRegime.HIGH_VOL: 3,
    MarketRegime.CRISIS: 4,
}

MLOverlay = Callable[[dict], dict]  # features -> {regime: prob}


def rules_regime(features: dict, *, atr_pct_high: Decimal = Decimal("3.0"),
                 atr_pct_crisis: Decimal = Decimal("6.0")) -> MarketRegime:
    adx = Decimal(features.get("adx", "0"))
    atr_pct = Decimal(features.get("atr_pct", "0"))
    ema21 = Decimal(features["ema21"])
    ema55 = Decimal(features["ema55"])
    price = Decimal(features["close"])
    bb_upper = Decimal(features["bb_upper"])
    bb_lower = Decimal(features["bb_lower"])

    if atr_pct >= atr_pct_crisis:
        return MarketRegime.CRISIS
    if atr_pct >= atr_pct_high:
        return MarketRegime.HIGH_VOL
    if adx > Decimal(25):
        return MarketRegime.TRENDING_UP if ema21 >= ema55 else MarketRegime.TRENDING_DOWN
    if adx < Decimal(20) and bb_lower <= price <= bb_upper:
        return MarketRegime.RANGING
    return MarketRegime.LOW_VOL


def detect_regime(features: dict, ml_overlay: Optional[MLOverlay] = None) -> MarketRegime:
    base = rules_regime(features)
    if ml_overlay is None:
        return base
    probs = ml_overlay(features)
    if not probs:
        return base
    ml_best = MarketRegime(max(probs, key=probs.get))
    # Favor the more conservative of the two on disagreement.
    return max((base, ml_best), key=lambda r: _CONSERVATISM[r])
