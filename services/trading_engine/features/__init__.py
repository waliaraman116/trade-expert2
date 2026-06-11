"""Feature calculation. Pure-Python, dependency-free indicators so backtest and
live use the exact same code (offline/online parity). Operates on a rolling
window of closed bars (list of dicts with o/h/l/c/v).
"""
from __future__ import annotations

from decimal import Decimal
from statistics import pstdev
from typing import Sequence

from pyshared.money import D


def _ema(values: Sequence[Decimal], period: int) -> Decimal:
    if not values:
        return Decimal(0)
    k = Decimal(2) / Decimal(period + 1)
    ema = values[0]
    for v in values[1:]:
        ema = v * k + ema * (Decimal(1) - k)
    return ema


def _sma(values: Sequence[Decimal], period: int) -> Decimal:
    window = values[-period:]
    return sum(window, Decimal(0)) / Decimal(len(window)) if window else Decimal(0)


def _rsi(closes: Sequence[Decimal], period: int = 14) -> Decimal:
    if len(closes) <= period:
        return Decimal(50)
    gains, losses = Decimal(0), Decimal(0)
    for i in range(-period, 0):
        diff = closes[i] - closes[i - 1]
        if diff >= 0:
            gains += diff
        else:
            losses -= diff
    if losses == 0:
        return Decimal(100)
    rs = (gains / period) / (losses / period)
    return Decimal(100) - (Decimal(100) / (Decimal(1) + rs))


def _atr(bars: Sequence[dict], period: int = 14) -> Decimal:
    if len(bars) < 2:
        return Decimal(0)
    trs = []
    for i in range(1, len(bars)):
        h, l = D(bars[i]["h"]), D(bars[i]["l"])
        pc = D(bars[i - 1]["c"])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    window = trs[-period:]
    return sum(window, Decimal(0)) / Decimal(len(window)) if window else Decimal(0)


def _adx(bars: Sequence[dict], period: int = 14) -> Decimal:
    """Simplified ADX proxy from directional movement; good enough for regime gating."""
    if len(bars) < period + 1:
        return Decimal(0)
    plus_dm, minus_dm, tr = Decimal(0), Decimal(0), Decimal(0)
    for i in range(-period, 0):
        up = D(bars[i]["h"]) - D(bars[i - 1]["h"])
        down = D(bars[i - 1]["l"]) - D(bars[i]["l"])
        plus_dm += up if (up > down and up > 0) else Decimal(0)
        minus_dm += down if (down > up and down > 0) else Decimal(0)
        tr += max(D(bars[i]["h"]) - D(bars[i]["l"]), Decimal(0))
    if tr == 0:
        return Decimal(0)
    di_plus = Decimal(100) * plus_dm / tr
    di_minus = Decimal(100) * minus_dm / tr
    denom = di_plus + di_minus
    if denom == 0:
        return Decimal(0)
    return Decimal(100) * abs(di_plus - di_minus) / denom


def compute_features(bars: Sequence[dict], *, tick_size: Decimal = Decimal("0.01"),
                     book: dict | None = None, opposing_news: bool = False) -> dict:
    """Compute the full feature dict consumed by all strategies.

    ``bars`` is an ordered list of recent closed bars: {o,h,l,c,v}. ``book`` is an
    optional order-book snapshot {bid_size, ask_size, bid, ask} for scalping.
    """
    closes = [D(b["c"]) for b in bars]
    vols = [D(b["v"]) for b in bars]
    price = closes[-1]

    ema21 = _ema(closes, 21)
    ema55 = _ema(closes, 55)
    ema8 = _ema(closes, 8)
    atr = _atr(bars)
    rsi = _rsi(closes)
    adx = _adx(bars)
    macd_hist = _ema(closes, 12) - _ema(closes, 26) - _ema(closes, 9)

    # Rate of change over 10 bars (%).
    roc = ((price - closes[-11]) / closes[-11] * Decimal(100)) if len(closes) > 11 else Decimal(0)

    # Volume z-score over the window.
    vol_mean = _sma(vols, len(vols))
    vol_sd = D(pstdev([float(v) for v in vols])) if len(vols) > 1 else Decimal(0)
    volume_z = ((vols[-1] - vol_mean) / vol_sd) if vol_sd > 0 else Decimal(0)

    # Bollinger bands (20, 2).
    bb_mid = _sma(closes, 20)
    bb_sd = D(pstdev([float(c) for c in closes[-20:]])) if len(closes) >= 2 else Decimal(0)
    bb_upper = bb_mid + Decimal(2) * bb_sd
    bb_lower = bb_mid - Decimal(2) * bb_sd
    bb_width = (bb_upper - bb_lower)
    bb_width_pct = (bb_width / bb_mid * Decimal(100)) if bb_mid > 0 else Decimal(0)

    # Recent range (last 20 bars excluding current).
    highs = [D(b["h"]) for b in bars[-21:-1]] or [price]
    lows = [D(b["l"]) for b in bars[-21:-1]] or [price]
    range_high = max(highs)
    range_low = min(lows)

    atr_pct = (atr / price * Decimal(100)) if price > 0 else Decimal(0)

    feats = {
        "close": str(price), "ema8": str(ema8), "ema21": str(ema21), "ema55": str(ema55),
        "atr": str(atr), "atr_pct": str(atr_pct), "rsi": str(rsi), "adx": str(adx),
        "macd_hist": str(macd_hist), "roc": str(roc), "volume_z": str(volume_z),
        "bb_upper": str(bb_upper), "bb_lower": str(bb_lower), "bb_mid": str(bb_mid),
        "bb_width": str(bb_width), "bb_width_pctile": str(min(bb_width_pct, Decimal(100))),
        "range_high": str(range_high), "range_low": str(range_low),
        "opposing_news": opposing_news,
    }

    if book:
        bid_sz, ask_sz = D(book.get("bid_size", 0)), D(book.get("ask_size", 0))
        total = bid_sz + ask_sz
        feats["ob_imbalance"] = str((bid_sz - ask_sz) / total) if total > 0 else "0"
        feats["spread"] = str(D(book.get("ask", 0)) - D(book.get("bid", 0)))
    return feats
