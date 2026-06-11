"""Read-only Copilot tools. The assistant can ONLY read state through these.

Any state-changing action (disable strategy, toggle preservation) is returned as a
confirm-required proposal and executed via the audited control API, never here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class Tool:
    name: str
    description: str
    fn: Callable[..., Any]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, name: str, description: str):
        def deco(fn: Callable[..., Any]):
            self._tools[name] = Tool(name, description, fn)
            return fn
        return deco

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def specs(self) -> list[dict]:
        return [{"name": t.name, "description": t.description} for t in self._tools.values()]

    def call(self, name: str, **kwargs) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"unknown tool: {name}")
        return tool.fn(**kwargs)


def build_default_tools(data_provider) -> ToolRegistry:
    """data_provider exposes read methods backed by the API/DB (injected for testability)."""
    reg = ToolRegistry()

    @reg.register("get_trade", "Fetch a trade/signal with rationale + feature contributions")
    def get_trade(signal_id: str) -> dict:
        return data_provider.get_trade(signal_id)

    @reg.register("get_portfolio", "Current positions, equity, exposure")
    def get_portfolio(account_id: str) -> dict:
        return data_provider.get_portfolio(account_id)

    @reg.register("get_risk_state", "Drawdown budget, limits, preservation/halt state")
    def get_risk_state(account_id: str) -> dict:
        return data_provider.get_risk_state(account_id)

    @reg.register("run_scenario", "Probabilistic scenario forecast for a symbol")
    def run_scenario(symbol: str, horizon: str = "24h") -> dict:
        return data_provider.run_scenario(symbol, horizon)

    @reg.register("query_analytics", "Performance analytics by strategy/regime/date")
    def query_analytics(account_id: str, **filters) -> dict:
        return data_provider.query_analytics(account_id, **filters)

    return reg
