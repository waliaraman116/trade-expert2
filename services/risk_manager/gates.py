"""The risk gauntlet. A signal must clear EVERY gate to become an OrderIntent.

Order matters: cheap/decisive checks first, sizing, then the cost/EV gate that
makes a tiny ($10) account mathematically viable.
"""
from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from pyshared.domain import AccountState, OrderIntent, RiskDecision, Signal
from pyshared.enums import Decision, Side

from .sizing import compute_qty


def _reject(reason: Decision, **detail) -> RiskDecision:
    return RiskDecision(approved=False, reason=reason.value, detail=detail)


def evaluate(
    account: AccountState,
    signal: Signal,
    *,
    realized_vol: Decimal,
    confidence_threshold: Decimal,
    daily_dd_limit: Decimal,
    weekly_dd_limit: Decimal,
    ev_min_margin: Decimal,
    in_blackout: bool,
    exposure_ok: bool,
    data_fresh: bool,
    broker_healthy: bool,
) -> RiskDecision:
    # 0. Pre-flight
    if account.is_halted:
        return _reject(Decision.HALTED)
    if not data_fresh or not broker_healthy:
        return _reject(Decision.REJECTED_EXPOSURE, why="stale_data_or_broker")

    # 1. Confidence
    conf = (signal.confidence or Decimal(0)) / Decimal(100)
    if conf < confidence_threshold:
        return _reject(Decision.REJECTED_CONFIDENCE, confidence=str(conf))

    # 2. News / event blackout
    if in_blackout:
        return _reject(Decision.REJECTED_BLACKOUT)

    # 3. Exposure / correlation caps (computed by caller)
    if not exposure_ok or account.preservation_mode:
        return _reject(Decision.REJECTED_EXPOSURE, preservation=account.preservation_mode)

    # 4. Drawdown budget
    daily_dd = (account.day_start_equity - account.equity) / account.day_start_equity
    weekly_dd = (account.week_start_equity - account.equity) / account.week_start_equity
    if daily_dd >= daily_dd_limit:
        return _reject(Decision.REJECTED_DRAWDOWN, scope="daily", dd=str(daily_dd))
    if weekly_dd >= weekly_dd_limit:
        return _reject(Decision.REJECTED_DRAWDOWN, scope="weekly", dd=str(weekly_dd))

    # 5. Position sizing
    qty = compute_qty(account, signal, realized_vol, confidence_threshold)
    if qty <= 0:
        return _reject(Decision.REJECTED_MIN_NOTIONAL, qty="0")

    inst = signal.instrument
    notional = qty * signal.entry_ref

    # 6. Cost / expected-value gate — the small-account survival gate.
    fees = notional * (inst.fee_bps_taker / Decimal(10_000)) * Decimal(2)  # entry+exit
    spread_slip = notional * Decimal("0.0008")                            # rough estimate
    expected_cost = fees + spread_slip

    pw = signal.prob_win or Decimal(0)
    avg_win = signal.avg_win or Decimal(0)
    avg_loss = signal.avg_loss or Decimal(0)
    expected_edge = pw * avg_win - (Decimal(1) - pw) * avg_loss
    ev = expected_edge - expected_cost
    if ev <= ev_min_margin:
        return _reject(Decision.REJECTED_COST, ev=str(ev), cost=str(expected_cost))

    # 7. Min-notional / lot
    if notional < inst.min_notional:
        return _reject(Decision.REJECTED_MIN_NOTIONAL, notional=str(notional),
                       min_notional=str(inst.min_notional))

    # APPROVED
    intent = OrderIntent(
        account_id=account.id,
        instrument=inst,
        side=signal.side,
        qty=qty,
        stop_price=signal.stop_ref,
        tp_price=signal.tp_ref,
        signal_id=uuid4(),
        idempotency_key=f"{account.id}:{inst.symbol}:{signal.ts.isoformat()}",
    )
    return RiskDecision(approved=True, reason=Decision.EXECUTED.value, intent=intent,
                        detail={"qty": str(qty), "ev": str(ev)})
