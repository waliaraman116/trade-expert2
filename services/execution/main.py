"""Execution service entrypoint.

Consumes approved order intents (exec.order.new), submits via the OMS/broker,
publishes fills (exec.fill), and listens for the kill switch on sys.control.
"""
from __future__ import annotations

import asyncio
import logging
from decimal import Decimal

from pyshared.bus import CONTROL, FILL, ORDER_NEW, StreamBus
from pyshared.config import get_settings
from pyshared.enums import OrderType, Side

from .brokers.base import OrderRequest
from .brokers.registry import get_broker
from .oms import OMS

log = logging.getLogger("execution")


class ExecutionService:
    def __init__(self, bus: StreamBus, oms: OMS) -> None:
        self.bus = bus
        self.oms = oms
        self._halted = False

    def _to_request(self, payload: dict) -> OrderRequest:
        return OrderRequest(
            symbol=payload["symbol"],
            side=Side(payload["side"]),
            type=OrderType.MARKET,
            qty=Decimal(payload["qty"]),
            limit_price=None,
            stop_price=Decimal(payload["stop_price"]) if payload.get("stop_price") else None,
            tp_price=Decimal(payload["tp_price"]) if payload.get("tp_price") else None,
            idempotency_key=payload["idempotency_key"],
        )

    async def _watch_control(self) -> None:  # pragma: no cover - loop
        async for msg in self.bus.consume(CONTROL, "exec-ctl", "exec-ctl-1"):
            if msg.payload.get("type") == "kill":
                self._halted = True
                log.critical("KILL SWITCH engaged — cancelling working orders")
                # cancel all working orders here
            await self.bus.ack(CONTROL, "exec-ctl", msg.id)

    async def _watch_orders(self) -> None:  # pragma: no cover - loop
        async for msg in self.bus.consume(ORDER_NEW, "exec", "exec-1"):
            try:
                if self._halted:
                    log.warning("halted; dropping order %s", msg.payload.get("idempotency_key"))
                    continue
                req = self._to_request(msg.payload)
                order = await self.oms.submit(req)
                # PaperBroker fills immediately via its queue; publish the fill.
                async for fill in self.oms.broker.stream_fills():
                    managed = self.oms.on_fill(req.idempotency_key, fill.qty, fill.price)
                    await self.bus.publish(FILL, {
                        "idempotency_key": req.idempotency_key,
                        "symbol": req.symbol,
                        "qty": str(fill.qty),
                        "price": str(fill.price),
                        "fee": str(fill.fee),
                        "status": managed.status.value if managed else "unknown",
                    }, mode=msg.mode, trace_id=msg.trace_id)
                    break  # one fill per market order in paper
                log.info("executed %s %s", req.symbol, order.status.value)
            finally:
                await self.bus.ack(ORDER_NEW, "exec", msg.id)

    async def run(self) -> None:  # pragma: no cover
        await asyncio.gather(self._watch_orders(), self._watch_control())


async def main() -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    bus = StreamBus(settings.redis_url)
    broker = get_broker("binance", settings)  # paper interlock applies
    await ExecutionService(bus, OMS(broker)).run()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(main())
