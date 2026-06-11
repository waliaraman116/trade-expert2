"""Alpaca adapter (stocks/ETFs + crypto, fractional shares, native paper trading).

Skeleton: wire to alpaca-py in production. Keys come from Secrets Manager, never
from the client. Defaults to the paper endpoint.
"""
from __future__ import annotations

from decimal import Decimal
from typing import AsyncIterator

from pyshared.enums import AssetClass

from .base import BrokerAdapter, FillEvent, HealthStatus, OrderAck, OrderRequest


class AlpacaBroker(BrokerAdapter):
    name = "alpaca"
    asset_classes = {AssetClass.STOCK, AssetClass.ETF, AssetClass.CRYPTO}
    supports_fractional = True
    supports_native_oco = True

    def __init__(self, key: str, secret: str, paper: bool = True) -> None:
        self._key = key
        self._secret = secret
        self._base = ("https://paper-api.alpaca.markets" if paper
                      else "https://api.alpaca.markets")
        # self._client = TradingClient(key, secret, paper=paper)  # alpaca-py

    async def get_account(self) -> dict:
        raise NotImplementedError("wire to alpaca-py TradingClient.get_account()")

    async def get_positions(self) -> list[dict]:
        raise NotImplementedError

    async def place_order(self, req: OrderRequest) -> OrderAck:
        # Map OrderRequest -> alpaca MarketOrderRequest/LimitOrderRequest with
        # bracket (take_profit + stop_loss) when supports_native_oco.
        raise NotImplementedError("wire to alpaca-py submit_order()")

    async def cancel_order(self, broker_order_id: str) -> None:
        raise NotImplementedError

    async def stream_fills(self) -> AsyncIterator[FillEvent]:
        raise NotImplementedError
        yield  # pragma: no cover

    def health(self) -> HealthStatus:
        return HealthStatus(healthy=bool(self._key), latency_ms=0.0,
                            detail="configured" if self._key else "missing_keys")
