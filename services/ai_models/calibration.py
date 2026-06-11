"""Probability calibration + quality metrics (Brier, reliability).

A model is only promoted if calibrated: a stated 70% should win ~70% of the time.
Isotonic-style binning calibrator, dependency-free.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Calibrator:
    """Piecewise calibration learned from (predicted_prob, outcome) pairs."""
    bins: int = 10
    mapping: list[float] = field(default_factory=list)  # per-bin empirical win rate

    def fit(self, preds: list[float], outcomes: list[int]) -> "Calibrator":
        buckets: list[list[int]] = [[] for _ in range(self.bins)]
        for p, y in zip(preds, outcomes):
            idx = min(int(p * self.bins), self.bins - 1)
            buckets[idx].append(y)
        self.mapping = [
            (sum(b) / len(b)) if b else (i + 0.5) / self.bins
            for i, b in enumerate(buckets)
        ]
        return self

    def calibrate(self, p: float) -> float:
        if not self.mapping:
            return p
        idx = min(int(p * self.bins), self.bins - 1)
        return self.mapping[idx]


def brier_score(preds: list[float], outcomes: list[int]) -> float:
    if not preds:
        return 0.0
    return sum((p - y) ** 2 for p, y in zip(preds, outcomes)) / len(preds)


def reliability_table(preds: list[float], outcomes: list[int], bins: int = 10) -> list[dict]:
    buckets: list[list[tuple[float, int]]] = [[] for _ in range(bins)]
    for p, y in zip(preds, outcomes):
        buckets[min(int(p * bins), bins - 1)].append((p, y))
    table = []
    for i, b in enumerate(buckets):
        if not b:
            continue
        avg_pred = sum(p for p, _ in b) / len(b)
        emp = sum(y for _, y in b) / len(b)
        table.append({"bin": i, "avg_pred": round(avg_pred, 4),
                      "empirical": round(emp, 4), "n": len(b)})
    return table
