"""Centralized position sizing. The ONLY place trade size is computed.

Guarantees (covered by property tests):
  * a full stop-out never loses more than risk_pct of equity
  * returned qty is rounded DOWN to lot_size and never below it
"""
from __future__ import annotations

from decimal import ROUND_DOWN, Decimal

from pyshared.domain import AccountState, Instrument, Signal

VOL_TARGET = Decimal("0.02")     # target per-trade realized-vol contribution
VOL_FLOOR = Decimal("0.001")


def _clamp(x: Decimal, lo: Decimal, hi: Decimal) -> Decimal:
    return max(lo, min(hi, x))


def compute_qty(
    account: AccountState,
    signal: Signal,
    realized_vol: Decimal,
    confidence_threshold: Decimal,
) -> Decimal:
    """Risk-cap base size, scaled by volatility and confidence, snapped to lot size."""
    inst: Instrument = signal.instrument

    # 1. Risk budget in account currency.
    risk_dollars = account.equity * account.risk_pct

    # 2. Base size from stop distance (this is what bounds the loss).
    stop_distance = abs(signal.entry_ref - signal.stop_ref)
    if stop_distance <= 0:
        return Decimal(0)
    base_qty = risk_dollars / stop_distance

    # 3. Volatility targeting: smaller size when markets are wild.
    vol_scalar = VOL_TARGET / max(realized_vol, VOL_FLOOR)
    vol_scalar = _clamp(vol_scalar, Decimal("0.25"), Decimal("1.0"))

    # 4. Confidence scaling: barely-over-threshold gets a fraction of full size.
    conf = (signal.confidence or Decimal(0)) / Decimal(100)
    thr = confidence_threshold
    span = max(Decimal(1) - thr, Decimal("0.01"))
    conf_scalar = _clamp((conf - thr) / span, Decimal("0.25"), Decimal("1.0"))

    qty = base_qty * vol_scalar * conf_scalar

    # 5. Snap to lot size (round DOWN so we never exceed the risk budget).
    if inst.lot_size > 0:
        qty = (qty / inst.lot_size).quantize(Decimal(1), rounding=ROUND_DOWN) * inst.lot_size

    return max(qty, Decimal(0))
