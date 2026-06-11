"""Tests for capital-tier compounding (promotion hysteresis + demotion)."""
from __future__ import annotations

from decimal import Decimal

from pyshared.enums import AssetClass, StrategyFamily

from risk_manager.compounding import allowed, resolve_tier, tier_for_equity


def test_tier_floor_is_crypto_only():
    tier = tier_for_equity(Decimal("10"))
    assert tier.level == 0
    assert tier.asset_classes == frozenset({AssetClass.CRYPTO})
    assert StrategyFamily.SCALP not in tier.families  # scalping disabled at floor


def test_promotion_requires_buffer():
    # At exactly $50 (tier1 floor) coming from tier0, hysteresis holds at tier0
    # until equity clears the buffer (50 * 1.05 = 52.5).
    assert resolve_tier(Decimal("50"), current_level=0).level == 0
    assert resolve_tier(Decimal("53"), current_level=0).level == 1


def test_demotion_is_immediate():
    # Drop from tier 2 back to a $40 balance -> immediately tier 0.
    assert resolve_tier(Decimal("40"), current_level=2).level == 0


def test_allowed_matrix():
    tier0 = tier_for_equity(Decimal("10"))
    assert allowed(tier0, AssetClass.CRYPTO, StrategyFamily.TREND) is True
    assert allowed(tier0, AssetClass.FOREX, StrategyFamily.TREND) is False
