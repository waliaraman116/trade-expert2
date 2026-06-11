"""Strategy contract. A strategy proposes an idea + invalidation. It NEVER sizes."""
from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import MarketRegime, StrategyFamily


class Strategy(ABC):
    family: StrategyFamily
    valid_regimes: set[MarketRegime]

    def __init__(self, strategy_id: UUID, params: dict | None = None) -> None:
        self.id = strategy_id
        self.params = params or {}

    def is_active(self, regime: MarketRegime) -> bool:
        return regime in self.valid_regimes

    @abstractmethod
    def evaluate(
        self,
        account: AccountState,
        instrument: Instrument,
        features: dict,
        regime: MarketRegime,
    ) -> Signal | None:
        """Return a Signal if conditions are met, else None."""
        raise NotImplementedError
