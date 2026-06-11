"""Strategy registry: maps StrategyFamily -> Strategy class."""
from __future__ import annotations

from pyshared.enums import StrategyFamily

from .base import Strategy
from .breakout import Breakout
from .mean_reversion import MeanReversion
from .momentum import Momentum
from .scalp import Scalp
from .trend import TrendFollowing
from .volatility import Volatility

REGISTRY: dict[StrategyFamily, type[Strategy]] = {
    StrategyFamily.TREND: TrendFollowing,
    StrategyFamily.MOMENTUM: Momentum,
    StrategyFamily.BREAKOUT: Breakout,
    StrategyFamily.MEAN_REVERSION: MeanReversion,
    StrategyFamily.SCALP: Scalp,
    StrategyFamily.VOLATILITY: Volatility,
}

__all__ = ["Strategy", "REGISTRY", "TrendFollowing", "Momentum", "Breakout",
           "MeanReversion", "Scalp", "Volatility"]
