"""Redis Streams helpers: the message bus for the hot path.

Thin async wrapper providing publish + consumer-group consume with at-least-once
delivery. Every message carries trace_id, mode, schema_version, ts.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, AsyncIterator

try:  # redis is optional at import time (tests don't need a live server)
    from redis import asyncio as aioredis
except Exception:  # pragma: no cover
    aioredis = None  # type: ignore

SCHEMA_VERSION = "1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def envelope(payload: dict[str, Any], mode: str, trace_id: str | None = None) -> dict[str, str]:
    return {
        "trace_id": trace_id or str(uuid.uuid4()),
        "mode": mode,
        "schema_version": SCHEMA_VERSION,
        "ts": _now(),
        "payload": json.dumps(payload, default=str),
    }


@dataclass
class Message:
    id: str
    trace_id: str
    mode: str
    ts: str
    payload: dict[str, Any]


class StreamBus:
    """Redis Streams bus. One instance per service."""

    def __init__(self, redis_url: str) -> None:
        if aioredis is None:  # pragma: no cover
            raise RuntimeError("redis package not installed")
        self._redis = aioredis.from_url(redis_url, decode_responses=True)

    async def publish(self, stream: str, payload: dict[str, Any], *, mode: str,
                      trace_id: str | None = None, maxlen: int = 10_000) -> str:
        return await self._redis.xadd(
            stream, envelope(payload, mode, trace_id), maxlen=maxlen, approximate=True
        )

    async def ensure_group(self, stream: str, group: str) -> None:
        try:
            await self._redis.xgroup_create(stream, group, id="0", mkstream=True)
        except Exception:
            pass  # group already exists

    async def consume(self, stream: str, group: str, consumer: str, *,
                     block_ms: int = 5000, count: int = 10) -> AsyncIterator[Message]:
        await self.ensure_group(stream, group)
        while True:
            resp = await self._redis.xreadgroup(
                group, consumer, {stream: ">"}, count=count, block=block_ms
            )
            if not resp:
                continue
            for _stream, entries in resp:
                for msg_id, fields in entries:
                    yield Message(
                        id=msg_id,
                        trace_id=fields.get("trace_id", ""),
                        mode=fields.get("mode", "paper"),
                        ts=fields.get("ts", ""),
                        payload=json.loads(fields.get("payload", "{}")),
                    )

    async def ack(self, stream: str, group: str, msg_id: str) -> None:
        await self._redis.xack(stream, group, msg_id)

    async def publish_pubsub(self, channel: str, payload: dict[str, Any]) -> None:
        await self._redis.publish(channel, json.dumps(payload, default=str))

    async def close(self) -> None:
        await self._redis.close()


# Canonical stream / channel names (see docs/01-architecture.md)
def md_stream(symbol: str, tf: str) -> str:
    return f"md.{symbol}.{tf}"


SCORE_REQ = "ai.score.req"
SCORE_RES = "ai.score.res"
ORDER_NEW = "exec.order.new"
FILL = "exec.fill"
CONTROL = "sys.control"
