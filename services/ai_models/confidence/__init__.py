"""Confidence scoring ensemble.

Production uses stacked GBM + sequence model + meta-labeler (see docs/05-ai-models.md).
This module ships a dependency-free, fully-deterministic HEURISTIC baseline that
implements the same interface (ConfidenceModel) so the pipeline runs end-to-end
without trained artifacts. A real model is swapped in via the registry.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from pyshared.money import D


@dataclass
class ScoreResult:
    confidence: Decimal       # 0..100
    prob_win: Decimal         # 0..1 (calibrated)
    expected_r: Decimal       # expected reward in R multiples
    contributions: dict       # feature -> signed contribution (explainability)


class ConfidenceModel(Protocol):
    name: str
    version: str

    def score(self, side: str, regime: str, features: dict) -> ScoreResult: ...


def _sigmoid(x: float) -> float:
    import math
    return 1.0 / (1.0 + math.exp(-x))


class HeuristicConfidence:
    """Transparent baseline: weighted evidence -> logit -> calibrated probability."""

    name = "confidence_heuristic"
    version = "0.1.0"

    def __init__(self, calibrator: "Calibrator | None" = None) -> None:
        self.calibrator = calibrator

    def score(self, side: str, regime: str, features: dict) -> ScoreResult:
        f = features
        long = side == "buy"
        contrib: dict[str, float] = {}

        def add(name: str, value: float) -> None:
            contrib[name] = round(value, 4)

        # Trend alignment.
        ema21, ema55 = float(D(f["ema21"])), float(D(f["ema55"]))
        trend = 1.0 if ema21 > ema55 else -1.0
        add("trend_alignment", 0.6 * trend * (1 if long else -1))

        # Momentum (RSI distance from 50, directional).
        rsi = float(D(f.get("rsi", 50)))
        add("rsi_momentum", 0.4 * ((rsi - 50) / 50) * (1 if long else -1))

        # ADX strength (regime conviction).
        adx = float(D(f.get("adx", 0)))
        add("adx_strength", 0.3 * min(adx / 50.0, 1.0))

        # Volume confirmation.
        vol_z = float(D(f.get("volume_z", 0)))
        add("volume_confirmation", 0.25 * max(min(vol_z / 3.0, 1.0), -1.0))

        # MACD histogram direction.
        macd = float(D(f.get("macd_hist", 0)))
        add("macd", 0.2 * (1 if (macd > 0) == long else -1))

        # News penalty.
        if f.get("opposing_news"):
            add("news_penalty", -0.5)

        logit = sum(contrib.values())
        prob = _sigmoid(2.0 * logit)
        if self.calibrator is not None:
            prob = self.calibrator.calibrate(prob)

        prob_d = D(round(prob, 5))
        # Expected R from prob assuming a 2R target / 1R stop default risk:reward.
        expected_r = prob_d * Decimal(2) - (Decimal(1) - prob_d) * Decimal(1)
        confidence = (prob_d * Decimal(100)).quantize(Decimal("0.01"))
        return ScoreResult(confidence=confidence, prob_win=prob_d,
                           expected_r=expected_r.quantize(Decimal("0.0001")),
                           contributions=contrib)
