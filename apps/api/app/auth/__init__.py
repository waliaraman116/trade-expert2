"""JWT auth: token issue/verify + FastAPI dependencies.

Broker keys never traverse the client. Live-trading control requires re-auth and
the LIVE_TRADING_ACK flag (checked in the control router).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

try:
    import jwt  # PyJWT
except Exception:  # pragma: no cover
    jwt = None  # type: ignore

import os

_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
_ALG = "HS256"
ACCESS_TTL = 3600
REFRESH_TTL = 7 * 24 * 3600

_bearer = HTTPBearer(auto_error=False)


@dataclass
class Principal:
    user_id: str
    role: str


def issue_token(user_id: str, role: str = "owner", ttl: int = ACCESS_TTL, kind: str = "access") -> str:
    assert jwt is not None, "PyJWT not installed"
    now = int(time.time())
    payload = {"sub": user_id, "role": role, "kind": kind, "iat": now, "exp": now + ttl}
    return jwt.encode(payload, _SECRET, algorithm=_ALG)


def verify_token(token: str) -> Principal:
    assert jwt is not None, "PyJWT not installed"
    try:
        data = jwt.decode(token, _SECRET, algorithms=[_ALG])
    except Exception as exc:  # invalid/expired
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    return Principal(user_id=data["sub"], role=data.get("role", "owner"))


async def current_user(creds: HTTPAuthorizationCredentials = Depends(_bearer)) -> Principal:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing credentials")
    return verify_token(creds.credentials)
