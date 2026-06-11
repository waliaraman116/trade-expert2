"""Risk + control endpoints (sensitive). Kill switch, mode switch, preservation."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import Principal, current_user
from ..schemas import KillSwitchRequest, ModeRequest, RiskConfigResponse

router = APIRouter(prefix="/api/v1", tags=["control"])


@router.get("/risk/config", response_model=RiskConfigResponse)
async def risk_config(user: Principal = Depends(current_user)) -> RiskConfigResponse:
    return RiskConfigResponse(
        risk_pct=os.getenv("RISK_PCT", "0.005"),
        confidence_threshold=os.getenv("CONFIDENCE_THRESHOLD", "0.62"),
        daily_dd_limit=os.getenv("DAILY_DD_LIMIT", "0.03"),
        weekly_dd_limit=os.getenv("WEEKLY_DD_LIMIT", "0.07"),
        ev_min_margin=os.getenv("EV_MIN_MARGIN", "0.0"),
    )


@router.post("/control/kill-switch")
async def kill_switch(req: KillSwitchRequest, user: Principal = Depends(current_user)) -> dict:
    # TODO: publish sys.control{type:kill, scope} to Redis (bus.CONTROL)
    return {"halted": True, "scope": req.scope, "by": user.user_id}


@router.post("/control/resume")
async def resume(user: Principal = Depends(current_user)) -> dict:
    return {"halted": False, "by": user.user_id}


@router.post("/control/mode")
async def switch_mode(req: ModeRequest, user: Principal = Depends(current_user)) -> dict:
    if req.mode == "live" and not req.ack:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "LIVE_TRADING_ACK required to enable live mode")
    return {"mode": req.mode, "live_enabled": req.mode == "live" and req.ack}


@router.post("/control/preservation")
async def preservation(on: bool = True, user: Principal = Depends(current_user)) -> dict:
    return {"preservation_mode": on}
