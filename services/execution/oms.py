"""Order Management System: order lifecycle state machine + idempotency.

Venue-agnostic. Drives a BrokerAdapter and tracks state transitions. Every order
is keyed by an idempotency_key so reconnects/retries never double-send.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from pyshared.enums import OrderStatus, OrderType, Side

from .brokers.base import BrokerAdapter, OrderAck, OrderRequest

log = logging.getLogger("oms")

# Allowed status transitions; anything else is rejected as invalid.
_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.SUBMITTED, OrderStatus.REJECTED},
    OrderStatus.SUBMITTED: {OrderStatus.PARTIAL, OrderStatus.FILLED,
                            OrderStatus.CANCELLED, OrderStatus.REJECTED, OrderStatus.EXPIRED},
    OrderStatus.PARTIAL: {OrderStatus.PARTIAL, OrderStatus.FILLED, OrderStatus.CANCELLED},
    OrderStatus.FILLED: set(),
    OrderStatus.CANCELLED: set(),
    OrderStatus.REJECTED: set(),
    OrderStatus.EXPIRED: set(),
}


@dataclass
class ManagedOrder:
    idempotency_key: str
    symbol: str
    side: Side
    qty: Decimal
    status: OrderStatus = OrderStatus.PENDING
    broker_order_id: Optional[str] = None
    filled_qty: Decimal = Decimal(0)
    avg_price: Decimal = Decimal(0)

    def can_transition(self, new: OrderStatus) -> bool:
        return new in _TRANSITIONS[self.status]


class OMS:
    def __init__(self, broker: BrokerAdapter) -> None:
        self.broker = broker
        self._orders: dict[str, ManagedOrder] = {}  # idempotency_key -> order

    def transition(self, order: ManagedOrder, new: OrderStatus) -> bool:
        if not order.can_transition(new):
            log.warning("invalid transition %s -> %s (%s)", order.status, new, order.idempotency_key)
            return False
        order.status = new
        return True

    async def submit(self, req: OrderRequest) -> ManagedOrder:
        # Idempotency: return existing order if we've seen this key.
        existing = self._orders.get(req.idempotency_key)
        if existing is not None:
            log.info("idempotent replay for %s", req.idempotency_key)
            return existing

        order = ManagedOrder(idempotency_key=req.idempotency_key, symbol=req.symbol,
                             side=req.side, qty=req.qty)
        self._orders[req.idempotency_key] = order

        ack: OrderAck = await self.broker.place_order(req)
        order.broker_order_id = ack.broker_order_id
        self.transition(order, OrderStatus.SUBMITTED if ack.accepted else OrderStatus.REJECTED)
        return order

    def on_fill(self, idempotency_key: str, qty: Decimal, price: Decimal) -> Optional[ManagedOrder]:
        order = self._orders.get(idempotency_key)
        if order is None:
            return None
        prev_notional = order.avg_price * order.filled_qty
        order.filled_qty += qty
        order.avg_price = ((prev_notional + price * qty) / order.filled_qty
                           if order.filled_qty > 0 else price)
        if order.filled_qty >= order.qty:
            self.transition(order, OrderStatus.FILLED)
        else:
            self.transition(order, OrderStatus.PARTIAL)
        return order

    async def cancel(self, idempotency_key: str) -> None:
        order = self._orders.get(idempotency_key)
        if order and order.broker_order_id:
            await self.broker.cancel_order(order.broker_order_id)
            self.transition(order, OrderStatus.CANCELLED)

    def get(self, idempotency_key: str) -> Optional[ManagedOrder]:
        return self._orders.get(idempotency_key)
