"""Trading engine service entrypoint.

Consumes closed bars from md.* streams, computes features, detects regime, routes
to strategies, and publishes candidate signals to ai.score.req for scoring.
"""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict, deque
from decimal import Decimal
from uuid import UUID

from pyshared.bus import SCORE_REQ, StreamBus, md_stream
from pyshared.config import get_settings
from pyshared.domain import AccountState, Instrument
from pyshared.enums import AssetClass, StrategyFamily

from .features import compute_features
from .regime import detect_regime
from .router import StrategyRouter

log = logging.getLogger("trading_engine")
WINDOW = 120  # bars kept per instrument


def _default_router() -> StrategyRouter:
    return StrategyRouter.from_families({
        StrategyFamily.TREND: {"id": UUID(int=1), "params": {}},
        StrategyFamily.MOMENTUM: {"id": UUID(int=2), "params": {}},
        StrategyFamily.BREAKOUT: {"id": UUID(int=3), "params": {}},
        StrategyFamily.MEAN_REVERSION: {"id": UUID(int=4), "params": {}},
        StrategyFamily.VOLATILITY: {"id": UUID(int=5), "params": {}},
        StrategyFamily.SCALP: {"id": UUID(int=6), "params": {}},
    })


class Engine:
    def __init__(self, bus: StreamBus, account: AccountState, instruments: dict[str, Instrument]) -> None:
        self.bus = bus
        self.account = account
        self.instruments = instruments
        self.router = _default_router()
        self.windows: dict[str, deque] = defaultdict(lambda: deque(maxlen=WINDOW))

    async def on_bar(self, symbol: str, bar: dict, mode: str) -> None:
        self.windows[symbol].append(bar)
        bars = list(self.windows[symbol])
        if len(bars) < 60:
            return  # warm-up
        inst = self.instruments.get(symbol)
        if inst is None:
            return

        feats = compute_features(bars, tick_size=inst.tick_size,
                                 book=bar.get("book"), opposing_news=bar.get("opposing_news", False))
        regime = detect_regime(feats)
        signal = self.router.generate(self.account, inst, feats, regime)
        if signal is None:
            return

        await self.bus.publish(SCORE_REQ, {
            "account_id": str(signal.account_id),
            "symbol": symbol,
            "strategy_id": str(signal.strategy_id),
            "side": signal.side.value,
            "regime": regime.value,
            "entry_ref": str(signal.entry_ref),
            "stop_ref": str(signal.stop_ref),
            "tp_ref": str(signal.tp_ref) if signal.tp_ref else None,
            "rationale": signal.rationale,
            "feature_snapshot": feats,
        }, mode=mode)
        log.info("signal %s %s @ %s regime=%s", symbol, signal.side.value, signal.entry_ref, regime.value)

    async def run(self, symbols_tf: list[tuple[str, str]]) -> None:
        async def consume(symbol: str, tf: str) -> None:
            async for msg in self.bus.consume(md_stream(symbol, tf), "engine", f"engine-{symbol}"):
                try:
                    await self.on_bar(symbol, msg.payload, msg.mode)
                finally:
                    await self.bus.ack(md_stream(symbol, tf), "engine", msg.id)

        await asyncio.gather(*(consume(s, tf) for s, tf in symbols_tf))


async def main() -> None:  # pragma: no cover - runtime entrypoint
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    bus = StreamBus(settings.redis_url)
    account = AccountState(
        id=UUID(int=100), equity=Decimal("10"), cash=Decimal("10"), capital_tier=0,
        risk_pct=settings.risk_pct, day_start_equity=Decimal("10"), week_start_equity=Decimal("10"),
    )
    instruments = {
        "BTC/USDT": Instrument(1, "BTC/USDT", AssetClass.CRYPTO, "binance", Decimal("0.01"),
                               Decimal("0.00000001"), Decimal("5"), Decimal("10"), Decimal("5")),
    }
    engine = Engine(bus, account, instruments)
    await engine.run([("BTC/USDT", "1m")])


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(main())
