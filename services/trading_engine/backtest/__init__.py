"""Event-driven backtester with a realistic cost model.

Same feature/regime/router/sizing code as live, so backtest results carry over.
Costs (fees + spread + slippage) are modeled per fill — critical for small accounts.
"""
from __future__ import annotations

from .engine import BacktestConfig, BacktestResult, Backtester
from .metrics import compute_metrics
from .walkforward import walk_forward

__all__ = ["Backtester", "BacktestConfig", "BacktestResult", "compute_metrics", "walk_forward"]
