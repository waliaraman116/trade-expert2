"""Canonical enums. MUST mirror the Postgres native enums in docs/02-database-design.md."""
from enum import Enum


class AssetClass(str, Enum):
    CRYPTO = "crypto"
    FOREX = "forex"
    STOCK = "stock"
    ETF = "etf"


class TradeMode(str, Enum):
    PAPER = "paper"
    LIVE = "live"


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class OrderStatus(str, Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class StrategyFamily(str, Enum):
    TREND = "trend"
    SCALP = "scalp"
    MOMENTUM = "momentum"
    BREAKOUT = "breakout"
    MEAN_REVERSION = "mean_reversion"
    VOLATILITY = "volatility"


class MarketRegime(str, Enum):
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGING = "ranging"
    HIGH_VOL = "high_vol"
    LOW_VOL = "low_vol"
    CRISIS = "crisis"


class Decision(str, Enum):
    EXECUTED = "executed"
    REJECTED_CONFIDENCE = "rejected_confidence"
    REJECTED_BLACKOUT = "rejected_blackout"
    REJECTED_EXPOSURE = "rejected_exposure"
    REJECTED_DRAWDOWN = "rejected_drawdown"
    REJECTED_COST = "rejected_cost"
    REJECTED_MIN_NOTIONAL = "rejected_min_notional"
    HALTED = "halted"
