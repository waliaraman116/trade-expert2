"""Circuit breakers: drawdown limits, consecutive-loss cooldown, capital
preservation, and the emergency kill switch. These can only *restrict* trading.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from pyshared.domain import AccountState


@dataclass
class BreakerConfig:
    daily_dd_limit: Decimal = Decimal("0.03")
    weekly_dd_limit: Decimal = Decimal("0.07")
    max_consecutive_losses: int = 4


@dataclass
class BreakerState:
    halt_new_today: bool = False
    halt_new_week: bool = False
    cooldown: bool = False
    preservation: bool = False
    reasons: list[str] = None  # type: ignore

    def __post_init__(self) -> None:
        if self.reasons is None:
            self.reasons = []


def evaluate_breakers(account: AccountState, cfg: BreakerConfig,
                      crisis_regime: bool = False) -> BreakerState:
    state = BreakerState()

    daily_dd = (account.day_start_equity - account.equity) / account.day_start_equity
    weekly_dd = (account.week_start_equity - account.equity) / account.week_start_equity

    if daily_dd >= cfg.daily_dd_limit:
        state.halt_new_today = True
        state.reasons.append(f"daily_dd_hit:{daily_dd:.4f}")
    if weekly_dd >= cfg.weekly_dd_limit:
        state.halt_new_week = True
        state.preservation = True
        state.reasons.append(f"weekly_dd_hit:{weekly_dd:.4f}")
    if account.consecutive_losses >= cfg.max_consecutive_losses:
        state.cooldown = True
        state.reasons.append(f"consecutive_losses:{account.consecutive_losses}")
    if crisis_regime:
        state.preservation = True
        state.reasons.append("crisis_regime")

    return state


def size_multiplier(state: BreakerState) -> Decimal:
    """How much to scale size down given active breakers (0 means no new trades)."""
    if state.halt_new_today or state.halt_new_week:
        return Decimal(0)
    if state.preservation:
        return Decimal("0.5")
    if state.cooldown:
        return Decimal("0.5")
    return Decimal(1)


class KillSwitch:
    """Process-local mirror of the global kill state (set via sys.control)."""

    def __init__(self) -> None:
        self._halted = False

    @property
    def halted(self) -> bool:
        return self._halted

    def engage(self) -> None:
        self._halted = True

    def reset(self) -> None:
        self._halted = False
