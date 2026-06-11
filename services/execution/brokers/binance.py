"""Binance adapter (crypto, tiny min-notional ~ $5-10, maker/taker fees).

Skeleton: wire to python-binance / ccxt in production. Request TRADE-only API
permissions, never withdrawal scope. Keys from Secrets Manager.
"""
from __future__ import annotations

from decimal import Decimal
from typing import AsyncIterator

from pyshared.enums import AssetClass

from .base import BrokerAdapter, FillEvent, HealthStatus, OrderAck, OrderRequest


class BinanceBroker(BrokerAdapter):
    name = "binance"
    asset_classes = {AssetClass.CRYPTO}
    supports_fractional = True
    supports_native_oco = True  # native OCO order type

    def __init__(self, key: str, secret: str, testnet: bool = True) -> None:
        self._key = key
        self._secret = secret
        self._testnet = testnet
        # self._client = AsyncClient.create(key, secret, testnet=testnet)

    async def get_account(self) -> dict:
        raise NotImplementedError("wire to python-binance get_account()")

    async def get_positions(self) -> list[dict]:
        raise NotImplementedError

    async def place_order(self, req: OrderRequest) -> OrderAck:
        # Spot: order_market/order_limit; attach OCO for SL+TP where supported.
        raise NotImplementedError("wire to python-binance create_order()")

    async def cancel_order(self, broker_order_id: str) -> None:
        raise NotImplementedError

    async def stream_fills(self) -> AsyncIterator[FillEvent]:
        raise NotImplementedError
        yield  # pragma: no cover

    def health(self) -> HealthStatus:
        return HealthStatus(healthy=bool(self._key), latency_ms=0.0,
                            detail="testnet" if self._testnet else "live")
