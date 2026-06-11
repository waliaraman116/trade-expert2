"""Signal generation engine using technical indicators and a confidence scoring model.

Generates BUY/SELL signals with confidence scores based on multiple technical 
factors. Uses a rule-based ensemble that mimics what an ML model would produce,
trainable once enough data is collected.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class SignalSide(Enum):
    BUY = "buy"
    SELL = "sell"
    NONE = "none"


class Regime(Enum):
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    RANGING = "ranging"
    HIGH_VOLATILITY = "high_volatility"


@dataclass
class TradeSignal:
    symbol: str
    side: SignalSide
    confidence: int  # 0-100
    entry_price: float
    stop_price: float
    take_profit: float
    regime: Regime
    strategy: str
    rationale: str


def detect_regime(features: dict) -> Regime:
    """Detect current market regime from features."""
    adx = features.get("adx", 0)
    ema_alignment = features.get("ema_alignment", 0)
    atr_pct = features.get("atr_pct", 0)
    bb_width = features.get("bb_width", 0)

    # High volatility regime
    if atr_pct > 3.0 or bb_width > 0.08:
        return Regime.HIGH_VOLATILITY

    # Trending up
    if adx > 25 and ema_alignment == 1:
        return Regime.TRENDING_UP

    # Trending down
    if adx > 25 and ema_alignment == -1:
        return Regime.TRENDING_DOWN

    # Ranging
    return Regime.RANGING


def generate_signal(symbol: str, features: dict, regime: Regime) -> Optional[TradeSignal]:
    """Generate a trade signal from computed features.
    
    Uses a multi-factor scoring approach:
    - Trend alignment (EMA stack, ADX)
    - Momentum (RSI, MACD, Stochastic)
    - Volume confirmation
    - Price action (breakouts, support/resistance)
    
    Returns None if no high-confidence signal exists.
    """
    if not features:
        return None

    close = features.get("close", 0)
    if close <= 0:
        return None

    atr = features.get("atr", 0)
    if atr <= 0:
        return None

    # ─── Score calculation ─────────────────────────────────────────────────
    buy_score = 0
    sell_score = 0

    # 1. Trend (0-30 points)
    ema_alignment = features.get("ema_alignment", 0)
    adx = features.get("adx", 0)
    trend_points = min(adx / 2, 15)  # ADX contributes up to 15

    if ema_alignment == 1:
        buy_score += trend_points + 15
    elif ema_alignment == -1:
        sell_score += trend_points + 15

    # 2. Momentum (0-25 points)
    rsi = features.get("rsi", 50)
    macd_hist = features.get("macd_histogram", 0)
    macd_cross_up = features.get("macd_cross_up", 0)
    macd_cross_down = features.get("macd_cross_down", 0)

    if rsi < 35:
        buy_score += 12  # Oversold bounce
    elif rsi > 65:
        sell_score += 12  # Overbought fade

    if macd_hist > 0:
        buy_score += 8
    elif macd_hist < 0:
        sell_score += 8

    if macd_cross_up:
        buy_score += 5
    if macd_cross_down:
        sell_score += 5

    # 3. Volume confirmation (0-15 points)
    volume_ratio = features.get("volume_ratio", 1)
    volume_thrust = features.get("volume_thrust", 0)

    if volume_ratio > 1.3:
        # Volume confirms direction
        if features.get("price_vs_ema8", 0) > 0:
            buy_score += min(volume_ratio * 5, 15)
        else:
            sell_score += min(volume_ratio * 5, 15)

    if volume_thrust:
        buy_score += 5 if features.get("roc_10", 0) > 0 else 0
        sell_score += 5 if features.get("roc_10", 0) < 0 else 0

    # 4. Breakout / price action (0-20 points)
    if features.get("breakout_high", 0):
        buy_score += 15
    if features.get("breakout_low", 0):
        sell_score += 15

    bb_position = features.get("bb_position", 0.5)
    if bb_position < 0.15:
        buy_score += 10  # Near lower BB = potential bounce
    elif bb_position > 0.85:
        sell_score += 10  # Near upper BB = potential reversal

    # 5. Stochastic (0-10 points)
    stoch_k = features.get("stoch_k", 50)
    stoch_d = features.get("stoch_d", 50)
    if stoch_k < 20 and stoch_k > stoch_d:
        buy_score += 10
    elif stoch_k > 80 and stoch_k < stoch_d:
        sell_score += 10

    # ─── Regime adjustment ─────────────────────────────────────────────────
    if regime == Regime.TRENDING_UP:
        buy_score *= 1.2
        sell_score *= 0.7
    elif regime == Regime.TRENDING_DOWN:
        sell_score *= 1.2
        buy_score *= 0.7
    elif regime == Regime.HIGH_VOLATILITY:
        # Be more cautious in high vol
        buy_score *= 0.8
        sell_score *= 0.8
    elif regime == Regime.RANGING:
        # Mean reversion works better
        if rsi < 30:
            buy_score *= 1.3
        elif rsi > 70:
            sell_score *= 1.3

    # ─── Determine signal ──────────────────────────────────────────────────
    # Normalize to 0-100 confidence
    max_possible = 100
    buy_confidence = int(min(buy_score / max_possible * 100, 100))
    sell_confidence = int(min(sell_score / max_possible * 100, 100))

    # ONLY take trades with strong confluence (high confidence = profitable)
    # Require multiple confirming factors
    min_factors_buy = sum([
        features.get("ema_alignment", 0) == 1,
        features.get("macd_histogram", 0) > 0,
        features.get("volume_ratio", 0) > 1.2,
        features.get("rsi", 50) < 65,
        features.get("adx", 0) > 20,
    ])
    min_factors_sell = sum([
        features.get("ema_alignment", 0) == -1,
        features.get("macd_histogram", 0) < 0,
        features.get("volume_ratio", 0) > 1.2,
        features.get("rsi", 50) > 35,
        features.get("adx", 0) > 20,
    ])

    # Need at least 3 confirming factors for a trade
    if min_factors_buy < 3:
        buy_confidence = int(buy_confidence * 0.6)  # Penalize weak confluence
    if min_factors_sell < 3:
        sell_confidence = int(sell_confidence * 0.6)

    # Pick stronger side
    if buy_confidence > sell_confidence and buy_confidence > 0:
        side = SignalSide.BUY
        confidence = buy_confidence
        # Tight risk: 0.8 ATR stop, 2.0 ATR target (2.5:1 reward/risk)
        stop_price = close - (atr * 0.8)
        take_profit = close + (atr * 2.0)
        strategy = _pick_strategy(features, regime, "buy")
    elif sell_confidence > buy_confidence and sell_confidence > 0:
        side = SignalSide.SELL
        confidence = sell_confidence
        stop_price = close + (atr * 0.8)
        take_profit = close - (atr * 2.0)
        strategy = _pick_strategy(features, regime, "sell")
    else:
        return None

    # Build rationale
    rationale = _build_rationale(features, side, regime)

    return TradeSignal(
        symbol=symbol,
        side=side,
        confidence=confidence,
        entry_price=close,
        stop_price=stop_price,
        take_profit=take_profit,
        regime=regime,
        strategy=strategy,
        rationale=rationale,
    )


def _pick_strategy(features: dict, regime: Regime, direction: str) -> str:
    """Pick the best strategy name based on what triggered the signal."""
    adx = features.get("adx", 0)
    breakout = features.get("breakout_high", 0) or features.get("breakout_low", 0)
    rsi = features.get("rsi", 50)

    if breakout:
        return "Breakout"
    if adx > 30 and regime in (Regime.TRENDING_UP, Regime.TRENDING_DOWN):
        return "Trend Following"
    if abs(rsi - 50) > 20:
        return "Momentum"
    if regime == Regime.RANGING:
        return "Mean Reversion"
    return "Momentum"


def _build_rationale(features: dict, side: SignalSide, regime: Regime) -> str:
    """Build human-readable rationale for the signal."""
    parts = []

    ema_alignment = features.get("ema_alignment", 0)
    if ema_alignment == 1:
        parts.append("EMA stack bullish (8>21>50)")
    elif ema_alignment == -1:
        parts.append("EMA stack bearish (8<21<50)")

    rsi = features.get("rsi", 50)
    if rsi < 30:
        parts.append(f"RSI oversold ({rsi:.0f})")
    elif rsi > 70:
        parts.append(f"RSI overbought ({rsi:.0f})")
    else:
        parts.append(f"RSI neutral ({rsi:.0f})")

    if features.get("macd_cross_up"):
        parts.append("MACD bullish cross")
    elif features.get("macd_cross_down"):
        parts.append("MACD bearish cross")

    if features.get("volume_thrust"):
        parts.append("Volume thrust confirmed")

    if features.get("breakout_high"):
        parts.append("20-bar high breakout")
    elif features.get("breakout_low"):
        parts.append("20-bar low breakdown")

    parts.append(f"Regime: {regime.value}")

    return "; ".join(parts)
