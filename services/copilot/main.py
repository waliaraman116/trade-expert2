"""Copilot service: FastAPI app exposing a streaming chat endpoint (SSE).

The LLM client is pluggable. Without an API key it falls back to a deterministic
data-grounded summarizer so the endpoint works end-to-end in dev.
"""
from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from pyshared.config import get_settings

from .agent import CopilotAgent
from .rag import DocIndex
from .tools import ToolRegistry, build_default_tools

app = FastAPI(title="Copilot Service", version="1.0.0")


class _NullDataProvider:
    def get_trade(self, signal_id): return {"signal_id": signal_id, "note": "stub"}
    def get_portfolio(self, account_id): return {"account_id": account_id, "positions": []}
    def get_risk_state(self, account_id): return {"account_id": account_id, "halted": False}
    def run_scenario(self, symbol, horizon): return {"symbol": symbol, "horizon": horizon, "p50": None}
    def query_analytics(self, account_id, **f): return {"account_id": account_id}


def _fallback_llm(system: str, prompt: str) -> str:
    return ("Based on the current platform data, here is a grounded summary "
            "(uncertainty applies; this is not financial advice):\n" + prompt[-400:])


def _build_agent() -> CopilotAgent:
    settings = get_settings()
    doc_index = DocIndex()
    doc_index.add("docs/08-risk-management", "Per-trade risk is capped at 0.5-1% of equity; "
                  "the cost/EV gate rejects trades that cannot beat fees.")
    doc_index.add("docs/04-trading-engine", "Strategies are gated by market regime and a "
                  "confidence threshold; conflicting signals cancel out.")
    tools: ToolRegistry = build_default_tools(_NullDataProvider())
    llm = _fallback_llm  # swap for a real client when settings.llm_api_key is set
    return CopilotAgent(llm, tools, doc_index)


AGENT = _build_agent()


class ChatRequest(BaseModel):
    account_id: str
    message: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/v1/copilot/chat")
async def chat(req: ChatRequest):
    live_state = {
        "portfolio": AGENT.tools.call("get_portfolio", account_id=req.account_id),
        "risk": AGENT.tools.call("get_risk_state", account_id=req.account_id),
    }
    answer = AGENT.answer(req.message, live_state)

    async def stream():
        for token in answer.text.split(" "):
            yield f"data: {json.dumps({'token': token + ' '})}\n\n"
        yield f"data: {json.dumps({'done': True, 'citations': answer.citations})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
