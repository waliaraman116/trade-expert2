"""Walk-forward analysis: roll an out-of-sample window across the series.

Guards against curve-fitting — a strategy must hold up across multiple OOS windows,
not just one in-sample backtest.
"""
from __future__ import annotations

from dataclasses import dataclass

from pyshared.domain import Instrument

from .engine import BacktestConfig, Backtester
from .metrics import compute_metrics
from ..router import StrategyRouter


@dataclass
class WalkForwardWindow:
    start: int
    end: int
    metrics: dict


def walk_forward(bars: list[dict], instrument: Instrument, router: StrategyRouter,
                 cfg: BacktestConfig, n_windows: int = 4) -> dict:
    """Split into n contiguous OOS windows; backtest each independently."""
    n = len(bars)
    if n < cfg.warmup * 2 or n_windows < 1:
        return {"windows": [], "robust": False}

    size = n // n_windows
    windows: list[WalkForwardWindow] = []
    for w in range(n_windows):
        lo = w * size
        hi = n if w == n_windows - 1 else (w + 1) * size
        segment = bars[lo:hi]
        if len(segment) <= cfg.warmup:
            continue
        result = Backtester(instrument, router, cfg).run(segment)
        windows.append(WalkForwardWindow(lo, hi, compute_metrics(result.equity_curve, result.trades)))

    positive = [w for w in windows if w.metrics.get("total_return", 0) > 0]
    robust = len(windows) > 0 and len(positive) >= max(1, int(0.75 * len(windows)))
    return {
        "windows": [{"start": w.start, "end": w.end, "metrics": w.metrics} for w in windows],
        "positive_windows": len(positive),
        "total_windows": len(windows),
        "robust": robust,
    }
