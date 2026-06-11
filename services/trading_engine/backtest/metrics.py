"""Performance metrics computed from a BacktestResult."""
from __future__ import annotations

import math
from decimal import Decimal

from pyshared.money import D


def compute_metrics(equity_curve: list[tuple[int, Decimal]], trades: list[dict]) -> dict:
    if not equity_curve:
        return {}

    equities = [float(e) for _, e in equity_curve]
    start, end = equities[0], equities[-1]
    total_return = (end - start) / start if start else 0.0

    # Per-step returns for Sharpe/Sortino.
    rets = [(equities[i] - equities[i - 1]) / equities[i - 1]
            for i in range(1, len(equities)) if equities[i - 1]]
    mean_r = sum(rets) / len(rets) if rets else 0.0
    sd = math.sqrt(sum((r - mean_r) ** 2 for r in rets) / len(rets)) if len(rets) > 1 else 0.0
    downside = [r for r in rets if r < 0]
    dsd = math.sqrt(sum(r ** 2 for r in downside) / len(downside)) if downside else 0.0
    ann = math.sqrt(252)  # rough; scale by bar frequency in real use
    sharpe = (mean_r / sd * ann) if sd else 0.0
    sortino = (mean_r / dsd * ann) if dsd else 0.0

    # Max drawdown.
    peak, max_dd = equities[0], 0.0
    for e in equities:
        peak = max(peak, e)
        max_dd = max(max_dd, (peak - e) / peak if peak else 0.0)

    # Trade stats.
    nets = [float(D(t["net"])) for t in trades]
    wins = [n for n in nets if n > 0]
    losses = [n for n in nets if n <= 0]
    win_rate = len(wins) / len(nets) if nets else 0.0
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = (gross_win / gross_loss) if gross_loss else (float("inf") if gross_win else 0.0)
    avg_win = (gross_win / len(wins)) if wins else 0.0
    avg_loss = (gross_loss / len(losses)) if losses else 0.0
    expectancy = (win_rate * avg_win - (1 - win_rate) * avg_loss) if nets else 0.0
    calmar = (total_return / max_dd) if max_dd else 0.0

    return {
        "total_return": round(total_return, 6),
        "final_equity": round(end, 6),
        "sharpe": round(sharpe, 4),
        "sortino": round(sortino, 4),
        "calmar": round(calmar, 4),
        "max_drawdown": round(max_dd, 6),
        "trades": len(nets),
        "win_rate": round(win_rate, 4),
        "profit_factor": round(profit_factor, 4) if profit_factor != float("inf") else None,
        "avg_win": round(avg_win, 6),
        "avg_loss": round(avg_loss, 6),
        "expectancy": round(expectancy, 6),
        "total_costs": round(sum(float(D(t["cost"])) for t in trades), 6),
    }
