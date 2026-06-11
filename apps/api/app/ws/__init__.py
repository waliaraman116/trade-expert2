"""WebSocket gateway: bridges Redis pub/sub channels to subscribed clients.

Channels: equity.{acct}, positions.{acct}, signals.{acct}, fills.{acct},
risk.{acct}, regime, heatmap (see docs/06-api-structure.md).
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field

from fastapi import WebSocket


@dataclass
class Subscription:
    ws: WebSocket
    channels: set[str] = field(default_factory=set)


class WSManager:
    """Tracks connected clients and their channel subscriptions."""

    def __init__(self) -> None:
        self._subs: list[Subscription] = []
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> Subscription:
        await ws.accept()
        sub = Subscription(ws=ws)
        async with self._lock:
            self._subs.append(sub)
        return sub

    async def disconnect(self, sub: Subscription) -> None:
        async with self._lock:
            if sub in self._subs:
                self._subs.remove(sub)

    def subscribe(self, sub: Subscription, channel: str) -> None:
        sub.channels.add(channel)

    def unsubscribe(self, sub: Subscription, channel: str) -> None:
        sub.channels.discard(channel)

    async def broadcast(self, channel: str, message: dict) -> None:
        payload = json.dumps({"channel": channel, **message}, default=str)
        dead: list[Subscription] = []
        for sub in list(self._subs):
            if channel in sub.channels:
                try:
                    await sub.ws.send_text(payload)
                except Exception:
                    dead.append(sub)
        for d in dead:
            await self.disconnect(d)

    async def pump_from_redis(self, redis_url: str, channels: list[str]) -> None:  # pragma: no cover
        """Subscribe to Redis pub/sub and fan out to websocket clients."""
        from redis import asyncio as aioredis
        redis = aioredis.from_url(redis_url, decode_responses=True)
        pubsub = redis.pubsub()
        await pubsub.psubscribe(*channels)
        async for msg in pubsub.listen():
            if msg.get("type") == "pmessage":
                channel = msg["channel"]
                data = json.loads(msg["data"])
                await self.broadcast(channel, {"type": "update", "data": data})
