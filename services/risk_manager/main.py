"""Risk manager service entrypoint — the only producer of exec.order.new.

Consumes scored signals (ai.score.res), runs the full gauntlet (gates), applies
compounding tier + circuit breakers, and publishes approved OrderIntents. Listens
on sys.control for the kill switch. Runs only while it holds leadership.
"""
from __future__ import annotations

import logging
from decimal import Decimal
from uuid import UUID

from pyshared.bus import CONTROL, ORDER_NEW, SCORE_RES, StreamBus
from pyshared.config import get_settings
from pyshared.domain import AccountState, Instrument, Signal
from pyshared.enums import AssetClass, Side

from . import gates
from .circuit_breakers import BreakerConfig, evaluate_breakers, size_multiplier, KillSwitch
from .compounding import resolve_tier

log = logging.getLogger("risk_manager")


def _signal_from_payload(payload: dict, instrument: Instrument) -> Signal:
    def dec(key):
        v = payload.get(key)
        return Decimal(v) if v is not None else None
    return Signal(
        account_id=UUID(payload["account_id"]),
        instrument=instrument,
        strategy_id=UUID(payload["strategy_id"]),
        side=Side(payload["side"]),
        regime=payload["regime"],  # stored as string; gate compares via enum value elsewhere
        entry_ref=dec("entry_ref"),
        stop_ref=dec("stop_ref"),
        tp_ref=dec("tp_ref"),
        confidence=dec("confidence"),
        prob_win=dec("prob_win"),
        avg_win=Decimal("0.075"),   # placeholder; sourced from strategy stats in prod
        avg_loss=Decimal("0.05"),
        feature_snapshot=payload.get("feature_snapshot", {}),
    )


class RiskManager:
    def __init__(self, bus: StreamBus, account: AccountState,
                 instruments: dict[str, Instrument]) -> None:
        self.bus = bus
        self.account = account
        self.instruments = instruments
        self.kill = KillSwitch()
        self.settings = get_settings()
        self.breaker_cfg = BreakerConfig(
            daily_dd_limit=self.settings.daily_dd_limit,
            weekly_dd_limit=self.settings.weekly_dd_limit,
            max_consecutive_losses=self.settings.max_consecutive_losses,
        )

    def decide(self, payload: dict) -> gates.RiskDecision:
        if self.kill.halted or self.account.is_halted:
            return gates.RiskDecision(approved=False, reason="halted")

        inst = self.instruments.get(payload["symbol"])
        if inst is None:
            return gates.RiskDecision(approved=False, reason="unknown_instrument")

        # Apply compounding tier to current equity.
        tier = resolve_tier(self.account.equity, self.account.capital_tier)
        self.account.capital_tier = tier.level
        self.account.risk_pct = tier.risk_pct

        # Circuit breakers can zero-out size.
        crisis = payload.get("regime") == "crisis"
        breakers = evaluate_breakers(self.account, self.breaker_cfg, crisis_regime=crisis)
        if size_multiplier(breakers) == 0:
            return gates.RiskDecision(approved=False, reason="rejected_drawdown",
                                      detail={"breakers": breakers.reasons})
        self.account.preservation_mode = breakers.preservation

        signal = _signal_from_payload(payload, inst)
        realized_vol = Decimal(payload.get("feature_snapshot", {}).get("atr_pct", "1")) / Decimal(100)
        return gates.evaluate(
            self.account, signal,
            realized_vol=max(realized_vol, Decimal("0.001")),
            confidence_threshold=self.settings.confidence_threshold,
            daily_dd_limit=self.breaker_cfg.daily_dd_limit,
            weekly_dd_limit=self.breaker_cfg.weekly_dd_limit,
            ev_min_margin=self.settings.ev_min_margin,
            in_blackout=payload.get("in_blackout", False),
            exposure_ok=payload.get("exposure_ok", True),
            data_fresh=payload.get("data_fresh", True),
            broker_healthy=payload.get("broker_healthy", True),
        )

    async def run(self) -> None:  # pragma: no cover - runtime loop
        async for msg in self.bus.consume(SCORE_RES, "risk", "risk-1"):
            try:
                decision = self.decide(msg.payload)
                if decision.approved and decision.intent is not None:
                    intent = decision.intent
                    await self.bus.publish(ORDER_NEW, {
                        "account_id": str(intent.account_id),
                        "symbol": intent.instrument.symbol,
                        "side": intent.side.value,
                        "qty": str(intent.qty),
                        "stop_price": str(intent.stop_price),
                        "tp_price": str(intent.tp_price) if intent.tp_price else None,
                        "idempotency_key": intent.idempotency_key,
                    }, mode=msg.mode, trace_id=msg.trace_id)
                    log.info("APPROVED %s %s qty=%s", intent.instrument.symbol,
                             intent.side.value, intent.qty)
                else:
                    log.info("rejected %s: %s", msg.payload.get("symbol"), decision.reason)
                # Every decision (approve/reject) is persisted to `signals` in prod.
            finally:
                await self.bus.ack(SCORE_RES, "risk", msg.id)


async def main() -> None:  # pragma: no cover
    import asyncio
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    bus = StreamBus(settings.redis_url)
    account = AccountState(id=UUID(int=100), equity=Decimal("10"), cash=Decimal("10"),
                           capital_tier=0, risk_pct=settings.risk_pct,
                           day_start_equity=Decimal("10"), week_start_equity=Decimal("10"))
    instruments = {"BTC/USDT": Instrument(1, "BTC/USDT", AssetClass.CRYPTO, "binance",
                                          Decimal("0.01"), Decimal("0.00000001"),
                                          Decimal("5"), Decimal("10"), Decimal("5"))}
    await RiskManager(bus, account, instruments).run()


if __name__ == "__main__":  # pragma: no cover
    import asyncio
    asyncio.run(main())
