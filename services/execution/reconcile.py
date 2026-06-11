"""Reconciliation: compare broker-reported positions/balances vs local ledger.

Drift beyond tolerance raises a risk_event and can trigger capital-preservation
mode or the kill switch.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Drift:
    symbol: str
    local_qty: Decimal
    broker_qty: Decimal

    @property
    def delta(self) -> Decimal:
        return self.broker_qty - self.local_qty


def reconcile_positions(local: dict[str, Decimal], broker: dict[str, Decimal],
                        tolerance: Decimal = Decimal("0.00000001")) -> list[Drift]:
    """Return positions whose quantity differs beyond tolerance."""
    symbols = set(local) | set(broker)
    drifts: list[Drift] = []
    for sym in symbols:
        lq = local.get(sym, Decimal(0))
        bq = broker.get(sym, Decimal(0))
        if abs(bq - lq) > tolerance:
            drifts.append(Drift(sym, lq, bq))
    return drifts


def reconcile_balance(local_cash: Decimal, broker_cash: Decimal,
                      tolerance: Decimal = Decimal("0.01")) -> Decimal | None:
    """Return the cash delta if it exceeds tolerance, else None."""
    delta = broker_cash - local_cash
    return delta if abs(delta) > tolerance else None
