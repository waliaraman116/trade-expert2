"""Accounts, portfolio, analytics endpoints (read-mostly)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..auth import Principal, current_user
from ..schemas import AccountResponse, PositionResponse

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])


@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(account_id: str, user: Principal = Depends(current_user)) -> AccountResponse:
    # TODO: load from Postgres via pyshared.db
    return AccountResponse(id=account_id, mode="paper", equity="10.00", cash="10.00",
                           capital_tier=0, preservation_mode=False, is_halted=False)


@router.get("/{account_id}/positions", response_model=list[PositionResponse])
async def positions(account_id: str, user: Principal = Depends(current_user)) -> list[PositionResponse]:
    return []


@router.get("/{account_id}/equity-curve")
async def equity_curve(account_id: str, interval: str = "1h",
                       user: Principal = Depends(current_user)) -> dict:
    return {"account_id": account_id, "interval": interval, "points": []}


@router.get("/{account_id}/analytics")
async def analytics(account_id: str, user: Principal = Depends(current_user)) -> dict:
    return {"sharpe": None, "sortino": None, "win_rate": None, "profit_factor": None,
            "max_drawdown": None, "expectancy": None}
