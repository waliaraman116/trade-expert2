"""Real risk management — enforced on every trade. No exceptions.

This is NOT a UI decoration. This module BLOCKS trades that violate risk rules.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
import logging

from signal_engine import TradeSignal, SignalSide

log = logging.getLogger("risk_manager")


@dataclass
class RiskState:
    """Live risk state tracked in memory."""
    equity: float = 0.0
    cash: float = 0.0
    day_start_equity: float = 0.0
    week_start_equity: float = 0.0
    open_positions: int = 0
    daily_pnl: float = 0.0
    consecutive_losses: int = 0
    total_trades_today: int = 0
    halted: bool = False
    preservation_mode: bool = False
    last_reset_date: str = ""
    trade_log: list = field(default_factory=list)


@dataclass
class RiskDecision:
    approved: bool
    reason: str
    position_size: float = 0.0  # qty to trade
    risk_dollars: float = 0.0   # $ at risk


class RiskManager:
    """Enforces all risk rules before any trade executes."""

    def __init__(
        self,
        risk_per_trade: float = 0.02,
        max_daily_loss: float = 0.05,
        max_positions: int = 3,
        confidence_threshold: int = 65,
        max_consecutive_losses: int = 3,
    ):
        self.risk_per_trade = risk_per_trade
        self.max_daily_loss = max_daily_loss
        self.max_positions = max_positions
        self.confidence_threshold = confidence_threshold
        self.max_consecutive_losses = max_consecutive_losses
        self.state = RiskState()

    def update_account(self, equity: float, cash: float, positions: int):
        """Update from broker account state."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # Reset daily tracking at day boundary
        if self.state.last_reset_date != today:
            self.state.day_start_equity = equity
            self.state.daily_pnl = 0.0
            self.state.total_trades_today = 0
            self.state.last_reset_date = today
            self.state.halted = False  # Reset daily halt

        self.state.equity = equity
        self.state.cash = cash
        self.state.open_positions = positions
        self.state.daily_pnl = equity - self.state.day_start_equity

    def evaluate(self, signal: TradeSignal) -> RiskDecision:
        """Run the full risk gauntlet. Returns approved/rejected with reason."""

        # ─── Gate 1: Kill switch ─────────────────────────────────────────────
        if self.state.halted:
            return RiskDecision(False, "HALTED: Trading suspended")

        # ─── Gate 2: Confidence threshold ────────────────────────────────────
        if signal.confidence < self.confidence_threshold:
            return RiskDecision(
                False,
                f"Confidence {signal.confidence}% < threshold {self.confidence_threshold}%"
            )

        # ─── Gate 3: Max positions ───────────────────────────────────────────
        if self.state.open_positions >= self.max_positions:
            return RiskDecision(
                False,
                f"Max positions reached ({self.state.open_positions}/{self.max_positions})"
            )

        # ─── Gate 4: Daily loss limit ────────────────────────────────────────
        daily_loss_pct = abs(min(self.state.daily_pnl, 0)) / self.state.day_start_equity if self.state.day_start_equity > 0 else 0
        if daily_loss_pct >= self.max_daily_loss:
            self.state.halted = True
            log.critical(
                "DAILY LOSS LIMIT HIT: %.2f%% >= %.2f%%. HALTING.",
                daily_loss_pct * 100, self.max_daily_loss * 100
            )
            return RiskDecision(False, f"Daily loss limit hit ({daily_loss_pct*100:.1f}%)")

        # ─── Gate 5: Consecutive losses ──────────────────────────────────────
        if self.state.consecutive_losses >= self.max_consecutive_losses:
            self.state.preservation_mode = True
            return RiskDecision(
                False,
                f"Consecutive losses ({self.state.consecutive_losses}) — preservation mode"
            )

        # ─── Gate 6: Sufficient equity ───────────────────────────────────────
        if self.state.equity < 1.0:
            return RiskDecision(False, "Insufficient equity (< $1)")

        # ─── Gate 7: Position sizing ─────────────────────────────────────────
        risk_dollars = self.state.equity * self.risk_per_trade
        stop_distance = abs(signal.entry_price - signal.stop_price)

        if stop_distance <= 0:
            return RiskDecision(False, "Invalid stop distance (0)")

        position_size = risk_dollars / stop_distance

        # Ensure we don't risk more than we have
        notional = position_size * signal.entry_price
        if notional > self.state.cash * 0.95:  # Leave 5% buffer
            position_size = (self.state.cash * 0.95) / signal.entry_price
            risk_dollars = position_size * stop_distance

        # Sanity check: risk should never exceed 5% in a single trade
        if risk_dollars > self.state.equity * 0.05:
            risk_dollars = self.state.equity * 0.05
            position_size = risk_dollars / stop_distance

        if position_size <= 0:
            return RiskDecision(False, "Position size too small")

        # ─── APPROVED ────────────────────────────────────────────────────────
        log.info(
            "APPROVED: %s %s | Confidence: %d%% | Size: %.6f | Risk: $%.4f (%.1f%%)",
            signal.side.value.upper(), signal.symbol,
            signal.confidence, position_size, risk_dollars,
            (risk_dollars / self.state.equity) * 100
        )

        return RiskDecision(
            approved=True,
            reason="All gates passed",
            position_size=position_size,
            risk_dollars=risk_dollars,
        )

    def record_trade_result(self, pnl: float):
        """Record a closed trade result for tracking."""
        self.state.total_trades_today += 1
        if pnl < 0:
            self.state.consecutive_losses += 1
        else:
            self.state.consecutive_losses = 0
            self.state.preservation_mode = False

    def kill_switch(self):
        """Emergency halt all trading."""
        self.state.halted = True
        log.critical("KILL SWITCH ACTIVATED — all trading halted")

    def resume(self):
        """Resume trading after halt."""
        self.state.halted = False
        self.state.preservation_mode = False
        self.state.consecutive_losses = 0
        log.info("Trading resumed")

    def get_status(self) -> dict:
        """Return current risk status for the dashboard."""
        daily_dd = abs(min(self.state.daily_pnl, 0)) / self.state.day_start_equity if self.state.day_start_equity > 0 else 0
        return {
            "equity": self.state.equity,
            "daily_pnl": self.state.daily_pnl,
            "daily_dd_pct": daily_dd * 100,
            "max_daily_loss_pct": self.max_daily_loss * 100,
            "open_positions": self.state.open_positions,
            "max_positions": self.max_positions,
            "consecutive_losses": self.state.consecutive_losses,
            "halted": self.state.halted,
            "preservation_mode": self.state.preservation_mode,
            "trades_today": self.state.total_trades_today,
        }
