"""Leader election so exactly one risk_manager is authoritative at a time.

Uses a Redis lock (SET NX PX) with periodic renewal. The non-leader runs as hot
standby and only takes over if the lease expires.
"""
from __future__ import annotations

import asyncio
import uuid

try:
    from redis import asyncio as aioredis
except Exception:  # pragma: no cover
    aioredis = None  # type: ignore

LOCK_KEY = "lock:risk_leader"
LEASE_MS = 5000
RENEW_S = 2.0


class LeaderElection:
    def __init__(self, redis_url: str) -> None:
        if aioredis is None:  # pragma: no cover
            raise RuntimeError("redis not installed")
        self._redis = aioredis.from_url(redis_url, decode_responses=True)
        self._token = str(uuid.uuid4())
        self._is_leader = False

    @property
    def is_leader(self) -> bool:
        return self._is_leader

    async def _try_acquire(self) -> bool:
        # NX = only if not exists; PX = lease in ms.
        ok = await self._redis.set(LOCK_KEY, self._token, nx=True, px=LEASE_MS)
        return bool(ok)

    async def _renew(self) -> bool:
        # Renew only if we still own the lock (compare token).
        lua = (
            "if redis.call('get', KEYS[1]) == ARGV[1] then "
            "return redis.call('pexpire', KEYS[1], ARGV[2]) else return 0 end"
        )
        res = await self._redis.eval(lua, 1, LOCK_KEY, self._token, LEASE_MS)
        return bool(res)

    async def run(self, on_leader_change=None) -> None:  # pragma: no cover - loop
        while True:
            if self._is_leader:
                renewed = await self._renew()
                if not renewed:
                    self._is_leader = False
                    if on_leader_change:
                        on_leader_change(False)
            else:
                if await self._try_acquire():
                    self._is_leader = True
                    if on_leader_change:
                        on_leader_change(True)
            await asyncio.sleep(RENEW_S)
