"""Pydantic request/response models. Money as decimal strings over the wire."""
from typing import Optional

from pydantic import BaseModel


class TokenResponse(BaseModel):
    access: str
    refresh: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: str
    password: str


class AccountResponse(BaseModel):
    id: str
    mode: str
    equity: str
    cash: str
    capital_tier: int
    preservation_mode: bool
    is_halted: bool


class PositionResponse(BaseModel):
    symbol: str
    side: str
    qty: str
    avg_entry: str
    unrealized: str
    stop_price: Optional[str] = None
    tp_price: Optional[str] = None


class SignalResponse(BaseModel):
    id: str
    symbol: str
    side: str
    regime: str
    confidence: str
    decision: str
    reject_reason: Optional[str] = None
    created_at: str


class RiskConfigResponse(BaseModel):
    risk_pct: str
    confidence_threshold: str
    daily_dd_limit: str
    weekly_dd_limit: str
    ev_min_margin: str


class KillSwitchRequest(BaseModel):
    scope: str = "account"  # account | global


class ModeRequest(BaseModel):
    mode: str               # paper | live
    ack: bool = False       # LIVE_TRADING_ACK
