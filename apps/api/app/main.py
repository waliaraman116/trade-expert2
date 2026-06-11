"""FastAPI gateway — the only public surface. REST + WebSocket fan-out.

Internal services communicate over Redis Streams. This app aggregates the routers
(auth, accounts, control) and bridges Redis pub/sub to WebSocket clients.
"""
from __future__ import annotations

import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .routers import accounts, auth, control
from .ws import WSManager

TRADING_MODE = os.getenv("TRADING_MODE", "paper")

app = FastAPI(title="AI Trading Platform API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(control.router)

ws_manager = WSManager()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "mode": TRADING_MODE}


@app.websocket("/api/v1/stream")
async def stream(ws: WebSocket) -> None:
    """Client sends {action:'subscribe'|'unsubscribe', channel:'equity.<acct>'}.
    Server fans out Redis pub/sub messages for subscribed channels."""
    sub = await ws_manager.connect(ws)
    try:
        while True:
            msg = await ws.receive_json()
            action = msg.get("action")
            channel = msg.get("channel", "")
            if action == "subscribe":
                ws_manager.subscribe(sub, channel)
                await ws.send_json({"type": "subscribed", "channel": channel})
            elif action == "unsubscribe":
                ws_manager.unsubscribe(sub, channel)
                await ws.send_json({"type": "unsubscribed", "channel": channel})
            elif action == "ping":
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(sub)
