"""Core domain models shared across services. Money is always Decimal, never float."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from .enums import AssetClass, MarketRegime, Side


@dataclass(frozen=True)
class Instrument:
    id: int
    symbol: str
    asset_class: AssetClass
    venue: str
    tick_size: Decimal
    lot_size: Decimal
    min_notional: Decimal      # critical gate for tiny accounts
    fee_bps_taker: Decimal
    fee_bps_maker: Decimal
    is_fractional: bool = True


@dataclass
class AccountState:
    id: UUID
    equity: Decimal
    cash: Decimal
    capital_tier: int
    risk_pct: Decimal
    day_start_equity: Decimal
    week_start_equity: Decimal
    consecutive_losses: int = 0
    preservation_mode: bool = False
    is_halted: bool = False


@dataclass
class Signal:
    """Strategy output: the idea + where it's invalidated. Strategies never size."""
    account_id: UUID
    instrument: Instrument
    strategy_id: UUID
    side: Side
    regime: MarketRegime
    entry_ref: Decimal
    stop_ref: Decimal                       # invalidation level (structure/ATR)
    tp_ref: Decimal | None = None
    confidence: Decimal | None = None       # filled by ai_models (0..100)
    prob_win: Decimal | None = None         # calibrated probability (0..1)
    avg_win: Decimal | None = None          # expected win in $ (for EV)
    avg_loss: Decimal | None = None         # expected loss in $ (for EV)
    rationale: dict = field(default_factory=dict)
    feature_snapshot: dict = field(default_factory=dict)
    ts: datetime = field(default_factory=datetime.utcnow)


@dataclass
class OrderIntent:
    """Only the risk manager produces this. Only execution consumes it."""
    account_id: UUID
    instrument: Instrument
    side: Side
    qty: Decimal
    stop_price: Decimal
    tp_price: Decimal | None
    signal_id: UUID
    idempotency_key: str


@dataclass
class RiskDecision:
    approved: bool
    reason: str                             # see enums.Decision
    intent: OrderIntent | None = None
    detail: dict = field(default_factory=dict)
