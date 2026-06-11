"""Paper broker: fills at reference price plus modeled slippage. Default in paper mode.

Uses the SAME modeled costs as the backtester so paper results are comparable to
both backtest and (eventually) live.
"""
from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import AsyncIterator
from uuid import uuid4

from pyshared.enums import AssetClass

from .base import BrokerAdapter, FillEvent, HealthStatus, OrderAck, OrderRequest

SLIPPAGE_BPS = Decimal("8")   # modeled; keep in sync with backtest cost model


class PaperBroker(BrokerAdapter):
    name = "paper"
    asset_classes = {AssetClass.CRYPTO, AssetClass.FOREX, AssetClass.STOCK, AssetClass.ETF}
    supports_fractional = True
    supports_native_oco = True

    def __init__(self, fee_bps_taker: Decimal = Decimal("10")) -> None:
        self._fee_bps = fee_bps_taker
        self._fills: asyncio.Queue[FillEvent] = asyncio.Queue()

    async def get_account(self) -> dict:
        return {"cash": "10.00", "buying_power": "10.00"}

    async def get_positions(self) -> list[dict]:
        return []

    async def place_order(self, req: OrderRequest) -> OrderAck:
        ref = req.limit_price or req.stop_price or Decimal("0")
        slip = ref * SLIPPAGE_BPS / Decimal(10_000)
        fill_price = ref + slip if req.side.value == "buy" else ref - slip
        fee = (req.qty * fill_price) * self._fee_bps / Decimal(10_000)
        order_id = str(uuid4())
        await self._fills.put(FillEvent(order_id, req.qty, fill_price, fee))
        return OrderAck(broker_order_id=order_id, accepted=True)

    async def cancel_order(self, broker_order_id: str) -> None:
        return None

    async def stream_fills(self) -> AsyncIterator[FillEvent]:
        while True:
            yield await self._fills.get()

    def health(self) -> HealthStatus:
        return HealthStatus(healthy=True, latency_ms=0.0)
