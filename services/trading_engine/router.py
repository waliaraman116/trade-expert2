"""Strategy router + multi-strategy arbitration.

Activates strategies valid in the current regime, collects candidate signals, then
arbitrates (merge same-direction, drop conflicting). Strategies never size.
"""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, Side

from .strategies import REGISTRY, Strategy


class StrategyRouter:
    def __init__(self, strategies: list[Strategy]) -> None:
        self._strategies = strategies

    @classmethod
    def from_families(cls, families_params: dict) -> "StrategyRouter":
        """families_params: {StrategyFamily: {"id": UUID, "params": {...}}}"""
        built: list[Strategy] = []
        for family, cfg in families_params.items():
            cls_ = REGISTRY[family]
            built.append(cls_(cfg.get("id", UUID(int=0)), cfg.get("params", {})))
        return cls(built)

    def generate(self, account: AccountState, instrument: Instrument,
                 features: dict, regime: MarketRegime) -> Signal | None:
        candidates: list[Signal] = []
        for strat in self._strategies:
            sig = strat.evaluate(account, instrument, features, regime)
            if sig is not None:
                candidates.append(sig)
        return self._arbitrate(candidates)

    @staticmethod
    def _arbitrate(candidates: list[Signal], conflict_delta: Decimal = Decimal(10)) -> Signal | None:
        if not candidates:
            return None
        longs = [c for c in candidates if c.side is Side.BUY]
        shorts = [c for c in candidates if c.side is Side.SELL]

        def best(group: list[Signal]) -> Signal | None:
            return max(group, key=lambda s: s.confidence or Decimal(0)) if group else None

        bl, bs = best(longs), best(shorts)
        if bl and not bs:
            return bl
        if bs and not bl:
            return bs
        if bl and bs:
            cl = bl.confidence or Decimal(0)
            cs = bs.confidence or Decimal(0)
            # Too close to call -> no edge -> no trade.
            if abs(cl - cs) < conflict_delta:
                return None
            return bl if cl > cs else bs
        return None
