"""Stop / take-profit / trailing-stop manager.

Uses native broker OCO when available; otherwise the OMS monitors live price and
fires exits locally. Trailing stops are always managed here (broker-agnostic).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from pyshared.enums import Side


@dataclass
class StopState:
    side: Side
    entry: Decimal
    stop: Decimal
    take_profit: Decimal | None
    trail_atr: Decimal                  # trailing distance in price units
    activation_r: Decimal = Decimal(1)  # activate trailing after +1R
    activated: bool = False

    @property
    def initial_risk(self) -> Decimal:
        return abs(self.entry - self.stop)


def update_trailing(state: StopState, price: Decimal) -> StopState:
    """Ratchet the stop in the favorable direction once activation_r is reached.
    The stop never moves against the position."""
    r = state.initial_risk
    if r <= 0:
        return state

    if state.side is Side.BUY:
        move_r = (price - state.entry) / r
        if move_r >= state.activation_r:
            state.activated = True
        if state.activated:
            new_stop = price - state.trail_atr
            state.stop = max(state.stop, new_stop)  # only upward
    else:
        move_r = (state.entry - price) / r
        if move_r >= state.activation_r:
            state.activated = True
        if state.activated:
            new_stop = price + state.trail_atr
            state.stop = min(state.stop, new_stop)  # only downward
    return state


def exit_triggered(state: StopState, price: Decimal) -> str | None:
    """Return 'stop' or 'take_profit' if an exit condition is met, else None."""
    if state.side is Side.BUY:
        if price <= state.stop:
            return "stop"
        if state.take_profit and price >= state.take_profit:
            return "take_profit"
    else:
        if price >= state.stop:
            return "stop"
        if state.take_profit and price <= state.take_profit:
            return "take_profit"
    return None
