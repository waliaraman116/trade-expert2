"""Tests for OMS lifecycle/idempotency and the stops/trailing manager."""
from __future__ import annotations

import asyncio
from decimal import Decimal

from pyshared.enums import OrderStatus, OrderType, Side

from execution.brokers.base import OrderRequest
from execution.brokers.paper import PaperBroker
from execution.oms import OMS
from execution.stops import StopState, exit_triggered, update_trailing


def _req(key="k1", qty="0.001", price="100") -> OrderRequest:
    return OrderRequest(symbol="BTC/USDT", side=Side.BUY, type=OrderType.MARKET,
                        qty=Decimal(qty), limit_price=Decimal(price), stop_price=Decimal("99"),
                        tp_price=Decimal("102"), idempotency_key=key)


def test_oms_idempotent_submit():
    async def run():
        oms = OMS(PaperBroker())
        o1 = await oms.submit(_req("dup"))
        o2 = await oms.submit(_req("dup"))  # same key
        assert o1 is o2  # no duplicate order
        assert o1.status in {OrderStatus.SUBMITTED, OrderStatus.REJECTED}
    asyncio.run(run())


def test_oms_fill_completes_order():
    async def run():
        oms = OMS(PaperBroker())
        await oms.submit(_req("f1", qty="0.001"))
        order = oms.on_fill("f1", Decimal("0.001"), Decimal("100"))
        assert order is not None
        assert order.status is OrderStatus.FILLED
        assert order.avg_price == Decimal("100")
    asyncio.run(run())


def test_trailing_stop_only_ratchets_up():
    state = StopState(side=Side.BUY, entry=Decimal("100"), stop=Decimal("99"),
                      take_profit=Decimal("110"), trail_atr=Decimal("1"),
                      activation_r=Decimal("1"))
    # Move to +2R (price 102): trailing activates, stop ratchets to 101.
    update_trailing(state, Decimal("102"))
    assert state.activated is True
    assert state.stop == Decimal("101")
    # Price pulls back to 101.5: stop must NOT move down.
    update_trailing(state, Decimal("101.5"))
    assert state.stop == Decimal("101")


def test_exit_triggered_long():
    state = StopState(side=Side.BUY, entry=Decimal("100"), stop=Decimal("99"),
                      take_profit=Decimal("102"), trail_atr=Decimal("1"))
    assert exit_triggered(state, Decimal("98")) == "stop"
    assert exit_triggered(state, Decimal("103")) == "take_profit"
    assert exit_triggered(state, Decimal("100.5")) is None
