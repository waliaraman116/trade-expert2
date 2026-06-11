"""AI models service entrypoint.

Consumes ai.score.req, scores each candidate signal with the active confidence model
(+ shadow models for monitoring), and publishes the scored signal to ai.score.res.
"""
from __future__ import annotations

import logging

from pyshared.bus import SCORE_REQ, SCORE_RES, StreamBus
from pyshared.config import get_settings

from .registry import ModelRegistry, default_registry

log = logging.getLogger("ai_models")


class Scorer:
    def __init__(self, bus: StreamBus, registry: ModelRegistry) -> None:
        self.bus = bus
        self.registry = registry

    def score_payload(self, payload: dict) -> dict:
        model = self.registry.active("confidence_heuristic")
        assert model is not None
        result = model.score(payload["side"], payload["regime"], payload["feature_snapshot"])

        # Shadow models score too (logged, not used to trade).
        shadow_scores = {
            f"{m.name}:{m.version}": str(m.score(payload["side"], payload["regime"],
                                                  payload["feature_snapshot"]).confidence)
            for m in self.registry.shadows("confidence_heuristic")
        }

        scored = dict(payload)
        scored.update({
            "confidence": str(result.confidence),
            "prob_win": str(result.prob_win),
            "expected_r": str(result.expected_r),
            "contributions": result.contributions,
            "model_name": model.name,
            "model_version": model.version,
            "shadow_scores": shadow_scores,
        })
        return scored

    async def run(self) -> None:  # pragma: no cover - runtime loop
        async for msg in self.bus.consume(SCORE_REQ, "ai", "ai-1"):
            try:
                scored = self.score_payload(msg.payload)
                await self.bus.publish(SCORE_RES, scored, mode=msg.mode, trace_id=msg.trace_id)
                log.info("scored %s conf=%s", scored.get("symbol"), scored["confidence"])
            finally:
                await self.bus.ack(SCORE_REQ, "ai", msg.id)


async def main() -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    bus = StreamBus(settings.redis_url)
    await Scorer(bus, default_registry()).run()


if __name__ == "__main__":  # pragma: no cover
    import asyncio
    asyncio.run(main())
