"""Decimal money helpers. Floats are banned in money paths."""
from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_EVEN, Decimal, getcontext

getcontext().prec = 38

ZERO = Decimal(0)


def D(value: object) -> Decimal:
    """Coerce anything to Decimal safely (via str to avoid float artifacts)."""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def quantize_to(value: Decimal, increment: Decimal, rounding: str = ROUND_DOWN) -> Decimal:
    """Snap ``value`` to a multiple of ``increment`` (e.g. lot_size / tick_size)."""
    if increment <= 0:
        return value
    return (value / increment).quantize(Decimal(1), rounding=rounding) * increment


def round_money(value: Decimal, places: int = 8) -> Decimal:
    q = Decimal(1).scaleb(-places)
    return value.quantize(q, rounding=ROUND_HALF_EVEN)


def bps(value: Decimal, basis_points: Decimal) -> Decimal:
    """Return ``value`` * basis_points / 10_000."""
    return value * basis_points / Decimal(10_000)


def pct(value: Decimal, percent: Decimal) -> Decimal:
    return value * percent / Decimal(100)
