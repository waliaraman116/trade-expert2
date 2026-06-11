"""Broker abstraction. Every venue implements this; the OMS is venue-agnostic."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import AsyncIterator, Protocol, runtime_checkable

from pyshared.enums import AssetClass, OrderType, Side


@dataclass
class OrderRequest:
    symbol: str
    side: Side
    type: OrderType
    qty: Decimal
    limit_price: Decimal | None
    stop_price: Decimal | None
    tp_price: Decimal | None
    idempotency_key: str


@dataclass
class OrderAck:
    broker_order_id: str
    accepted: bool
    message: str = ""


@dataclass
class FillEvent:
    broker_order_id: str
    qty: Decimal
    price: Decimal
    fee: Decimal


@dataclass
class HealthStatus:
    healthy: bool
    latency_ms: float
    detail: str = ""


@runtime_checkable
class BrokerAdapter(Protocol):
    name: str
    asset_classes: set[AssetClass]
    supports_fractional: bool
    supports_native_oco: bool

    async def get_account(self) -> dict: ...
    async def get_positions(self) -> list[dict]: ...
    async def place_order(self, req: OrderRequest) -> OrderAck: ...
    async def cancel_order(self, broker_order_id: str) -> None: ...
    async def stream_fills(self) -> AsyncIterator[FillEvent]: ...
    def health(self) -> HealthStatus: ...
