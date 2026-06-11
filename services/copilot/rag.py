"""Context retrieval for the Copilot.

Pulls relevant platform state (recent signals, positions, risk events) plus design
docs so answers are grounded. Lightweight keyword retrieval here; production uses a
vector store over docs + structured queries for live state.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ContextChunk:
    source: str
    text: str


class DocIndex:
    """Tiny in-memory keyword index over design docs / knowledge snippets."""

    def __init__(self) -> None:
        self._chunks: list[ContextChunk] = []

    def add(self, source: str, text: str) -> None:
        self._chunks.append(ContextChunk(source, text))

    def search(self, query: str, k: int = 3) -> list[ContextChunk]:
        terms = set(re.findall(r"\w+", query.lower()))
        if not terms:
            return []
        scored = []
        for c in self._chunks:
            words = set(re.findall(r"\w+", c.text.lower()))
            score = len(terms & words)
            if score:
                scored.append((score, c))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:k]]


def build_context(query: str, *, doc_index: DocIndex, live_state: dict) -> str:
    """Compose a grounded context block from docs + live state."""
    parts: list[str] = ["## Live state", str(live_state)]
    docs = doc_index.search(query)
    if docs:
        parts.append("## Reference")
        parts.extend(f"[{c.source}] {c.text}" for c in docs)
    return "\n".join(parts)
