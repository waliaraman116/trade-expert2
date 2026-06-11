"""Automatic compounding via capital tiers (see docs/08-risk-management.md).

Sizing is always a % of current equity (intrinsic compounding). Tiers additionally
change *behavior* — allowed asset classes, strategies, risk %, concurrency — as the
account grows. Demotion is faster than promotion to protect gains.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from pyshared.enums import AssetClass, StrategyFamily


@dataclass(frozen=True)
class Tier:
    level: int
    min_equity: Decimal
    max_equity: Decimal
    risk_pct: Decimal
    asset_classes: frozenset[AssetClass]
    families: frozenset[StrategyFamily]
    max_concurrent: int


TIERS: list[Tier] = [
    Tier(0, Decimal("0"), Decimal("50"), Decimal("0.005"),
         frozenset({AssetClass.CRYPTO}),
         frozenset({StrategyFamily.TREND, StrategyFamily.MEAN_REVERSION}), 1),
    Tier(1, Decimal("50"), Decimal("250"), Decimal("0.006"),
         frozenset({AssetClass.CRYPTO, AssetClass.STOCK, AssetClass.ETF}),
         frozenset({StrategyFamily.TREND, StrategyFamily.MEAN_REVERSION,
                    StrategyFamily.MOMENTUM}), 3),
    Tier(2, Decimal("250"), Decimal("2000"), Decimal("0.0075"),
         frozenset({AssetClass.CRYPTO, AssetClass.STOCK, AssetClass.ETF, AssetClass.FOREX}),
         frozenset({StrategyFamily.TREND, StrategyFamily.MEAN_REVERSION,
                    StrategyFamily.MOMENTUM, StrategyFamily.BREAKOUT}), 4),
    Tier(3, Decimal("2000"), Decimal("25000"), Decimal("0.0085"),
         frozenset(AssetClass),
         frozenset(StrategyFamily), 6),
    Tier(4, Decimal("25000"), Decimal("1e12"), Decimal("0.01"),
         frozenset(AssetClass), frozenset(StrategyFamily), 10),
]

# Hysteresis: must exceed promotion band by this fraction for confirmation.
PROMOTE_BUFFER = Decimal("1.05")


def tier_for_equity(equity: Decimal) -> Tier:
    for tier in TIERS:
        if tier.min_equity <= equity < tier.max_equity:
            return tier
    return TIERS[-1]


def resolve_tier(equity: Decimal, current_level: int) -> Tier:
    """Apply hysteresis: promote slowly (needs buffer), demote immediately."""
    target = tier_for_equity(equity)
    if target.level > current_level:
        # Require equity to clear the promotion threshold by the buffer.
        needed = TIERS[current_level].max_equity * PROMOTE_BUFFER
        if equity < needed:
            return TIERS[current_level]
    return target


def allowed(tier: Tier, asset_class: AssetClass, family: StrategyFamily) -> bool:
    return asset_class in tier.asset_classes and family in tier.families
