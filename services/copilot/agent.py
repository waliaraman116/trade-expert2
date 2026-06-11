"""Copilot agent orchestration with guardrails.

The agent is READ/ADVISORY by default. It grounds answers in platform data, never
gives external financial advice or return promises, and surfaces any state-changing
action as a confirm-required proposal (executed via the audited control API).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .rag import DocIndex, build_context
from .tools import ToolRegistry

SYSTEM_PROMPT = (
    "You are the trading platform's Copilot. Answer ONLY from the provided platform "
    "data and reference context. Always quantify uncertainty. Never give external "
    "financial advice, never promise returns, never claim to predict the future. "
    "Forecasts are probabilistic scenarios, not certainties. For any action that would "
    "change system state, return a proposal that requires explicit human confirmation; "
    "do not claim to have executed it."
)

# Phrases that indicate the model is overstepping advisory bounds.
_BANNED = ["guaranteed", "guarantee profit", "you should invest", "definitely will",
           "risk-free", "can't lose", "cannot lose"]


@dataclass
class ProposedAction:
    action: str            # e.g. "disable_strategy"
    params: dict
    requires_confirmation: bool = True


@dataclass
class CopilotAnswer:
    text: str
    citations: list[str] = field(default_factory=list)
    proposed_actions: list[ProposedAction] = field(default_factory=list)


# An LLM client is injected: callable(system, prompt) -> str.
LLMClient = Callable[[str, str], str]


class CopilotAgent:
    def __init__(self, llm: LLMClient, tools: ToolRegistry, doc_index: DocIndex) -> None:
        self.llm = llm
        self.tools = tools
        self.doc_index = doc_index

    def _guard(self, text: str) -> str:
        low = text.lower()
        if any(b in low for b in _BANNED):
            return ("I can't make guarantees about returns or give investment advice. "
                    "Here is what the platform data shows instead, with appropriate uncertainty.")
        return text

    def answer(self, question: str, live_state: dict) -> CopilotAnswer:
        context = build_context(question, doc_index=self.doc_index, live_state=live_state)
        prompt = f"{context}\n\n## Question\n{question}\n\nGround your answer in the above."
        raw = self.llm(SYSTEM_PROMPT, prompt)
        text = self._guard(raw)
        citations = [c.source for c in self.doc_index.search(question)]
        return CopilotAnswer(text=text, citations=citations)
