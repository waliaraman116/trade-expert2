"""Auth endpoints: login / refresh / logout."""
from __future__ import annotations

from fastapi import APIRouter

from ..auth import REFRESH_TTL, issue_token, verify_token
from ..schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest) -> TokenResponse:
    # TODO: verify password_hash against users table; demo issues for any email.
    user_id = req.email
    return TokenResponse(
        access=issue_token(user_id, kind="access"),
        refresh=issue_token(user_id, kind="refresh", ttl=REFRESH_TTL),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(refresh_token: str) -> TokenResponse:
    principal = verify_token(refresh_token)
    return TokenResponse(
        access=issue_token(principal.user_id, principal.role, kind="access"),
        refresh=issue_token(principal.user_id, principal.role, kind="refresh", ttl=REFRESH_TTL),
    )


@router.post("/logout")
async def logout() -> dict:
    # Stateless JWT: client discards tokens; server maintains a denylist in prod.
    return {"ok": True}
