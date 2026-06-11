"""Technical indicators computed on real market data.

Uses the `ta` library for battle-tested indicator implementations.
Returns a feature dictionary used by the signal engine.
"""
import numpy as np
import pandas as pd
import ta


def compute_features(df: pd.DataFrame) -> dict:
    """Compute all technical features from OHLCV dataframe.
    
    Args:
        df: DataFrame with columns [open, high, low, close, volume]
    
    Returns:
        Dictionary of feature name -> value (latest bar)
    """
    if len(df) < 50:
        return {}

    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    features = {}

    # ─── Trend Indicators ────────────────────────────────────────────────────
    # EMAs
    ema_8 = ta.trend.ema_indicator(close, window=8)
    ema_21 = ta.trend.ema_indicator(close, window=21)
    ema_50 = ta.trend.ema_indicator(close, window=50)

    features["ema_8"] = ema_8.iloc[-1]
    features["ema_21"] = ema_21.iloc[-1]
    features["ema_50"] = ema_50.iloc[-1]
    features["price_vs_ema8"] = (close.iloc[-1] - ema_8.iloc[-1]) / ema_8.iloc[-1]
    features["price_vs_ema21"] = (close.iloc[-1] - ema_21.iloc[-1]) / ema_21.iloc[-1]
    features["price_vs_ema50"] = (close.iloc[-1] - ema_50.iloc[-1]) / ema_50.iloc[-1]
    features["ema_alignment"] = 1 if ema_8.iloc[-1] > ema_21.iloc[-1] > ema_50.iloc[-1] else (
        -1 if ema_8.iloc[-1] < ema_21.iloc[-1] < ema_50.iloc[-1] else 0
    )

    # ADX
    adx = ta.trend.ADXIndicator(high, low, close, window=14)
    features["adx"] = adx.adx().iloc[-1]
    features["di_plus"] = adx.adx_pos().iloc[-1]
    features["di_minus"] = adx.adx_neg().iloc[-1]
    features["trend_strength"] = features["adx"]

    # MACD
    macd = ta.trend.MACD(close, window_slow=26, window_fast=12, window_sign=9)
    features["macd"] = macd.macd().iloc[-1]
    features["macd_signal"] = macd.macd_signal().iloc[-1]
    features["macd_histogram"] = macd.macd_diff().iloc[-1]
    features["macd_cross_up"] = 1 if (
        macd.macd().iloc[-1] > macd.macd_signal().iloc[-1] and
        macd.macd().iloc[-2] <= macd.macd_signal().iloc[-2]
    ) else 0
    features["macd_cross_down"] = 1 if (
        macd.macd().iloc[-1] < macd.macd_signal().iloc[-1] and
        macd.macd().iloc[-2] >= macd.macd_signal().iloc[-2]
    ) else 0

    # ─── Momentum Indicators ─────────────────────────────────────────────────
    # RSI
    rsi = ta.momentum.RSIIndicator(close, window=14)
    features["rsi"] = rsi.rsi().iloc[-1]
    features["rsi_oversold"] = 1 if features["rsi"] < 30 else 0
    features["rsi_overbought"] = 1 if features["rsi"] > 70 else 0

    # Stochastic
    stoch = ta.momentum.StochasticOscillator(high, low, close, window=14, smooth_window=3)
    features["stoch_k"] = stoch.stoch().iloc[-1]
    features["stoch_d"] = stoch.stoch_signal().iloc[-1]

    # Rate of Change
    features["roc_10"] = ta.momentum.roc(close, window=10).iloc[-1]
    features["roc_20"] = ta.momentum.roc(close, window=20).iloc[-1]

    # ─── Volatility Indicators ───────────────────────────────────────────────
    # ATR
    atr = ta.volatility.AverageTrueRange(high, low, close, window=14)
    features["atr"] = atr.average_true_range().iloc[-1]
    features["atr_pct"] = features["atr"] / close.iloc[-1] * 100

    # Bollinger Bands
    bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)
    features["bb_upper"] = bb.bollinger_hband().iloc[-1]
    features["bb_lower"] = bb.bollinger_lband().iloc[-1]
    features["bb_width"] = (features["bb_upper"] - features["bb_lower"]) / close.iloc[-1]
    features["bb_position"] = (close.iloc[-1] - features["bb_lower"]) / (
        features["bb_upper"] - features["bb_lower"]
    ) if features["bb_upper"] != features["bb_lower"] else 0.5

    # ─── Volume Indicators ───────────────────────────────────────────────────
    features["volume_sma20"] = volume.rolling(20).mean().iloc[-1]
    features["volume_ratio"] = volume.iloc[-1] / features["volume_sma20"] if features["volume_sma20"] > 0 else 1
    features["volume_thrust"] = 1 if features["volume_ratio"] > 1.5 else 0

    # OBV trend
    obv = ta.volume.OnBalanceVolumeIndicator(close, volume)
    obv_series = obv.on_balance_volume()
    features["obv_slope"] = (obv_series.iloc[-1] - obv_series.iloc[-5]) / abs(obv_series.iloc[-5]) if obv_series.iloc[-5] != 0 else 0

    # ─── Price Action ────────────────────────────────────────────────────────
    features["close"] = close.iloc[-1]
    features["high_20"] = high.rolling(20).max().iloc[-1]
    features["low_20"] = low.rolling(20).min().iloc[-1]
    features["breakout_high"] = 1 if close.iloc[-1] >= features["high_20"] else 0
    features["breakout_low"] = 1 if close.iloc[-1] <= features["low_20"] else 0

    # Candle body ratio
    body = abs(close.iloc[-1] - df["open"].iloc[-1])
    full_range = high.iloc[-1] - low.iloc[-1]
    features["body_ratio"] = body / full_range if full_range > 0 else 0

    # Higher high / lower low
    features["higher_high"] = 1 if high.iloc[-1] > high.iloc[-2] else 0
    features["lower_low"] = 1 if low.iloc[-1] < low.iloc[-2] else 0

    # Clean NaN
    for k, v in features.items():
        if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
            features[k] = 0.0

    return features
