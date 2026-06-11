# 04 · Trading Engine Logic

The engine turns raw market data into **risk-checked order intents**. It is a pipeline,
not a monolith: features → regime → strategy routing → candidate signals → AI scoring →
risk gate. This doc covers everything up to the AI score; scoring is in
[`05-ai-models.md`](05-ai-models.md), the risk gate in [`08-risk-management.md`](08-risk-management.md).

```
Bar/Tick → FeatureCalculator → RegimeDetector → StrategyRouter
              → [active Strategy workers] → candidate Signals
              → AI confidence score → RiskManager → Order intent
```

---

## 1. Feature calculation

Computed per instrument/timeframe, cached in Redis (`feat:{symbol}`), and snapshotted into
each `signals.feature_snapshot` for auditability.

| Group | Examples |
|-------|----------|
| Trend | EMA(8/21/55/200), MACD, ADX, Supertrend, slope of regression |
| Momentum | RSI, Stochastic, ROC, CCI, RSI divergence flag |
| Volatility | ATR, ATR%, Bollinger width, Keltner, realized vol, GARCH est. |
| Volume/flow | OBV, VWAP distance, volume z-score, delta (buy/sell imbalance) |
| Structure | swing highs/lows, support/resistance zones, range bounds, BOS/CHOCH |
| Microstructure (scalp) | order-book imbalance, spread, depth, micro-price |
| Context | session, time-to-news (econ calendar), funding rate, sentiment, on-chain |

All indicators are computed incrementally (streaming) where possible to hit the latency
budget. Library: `pandas-ta` / `ta-lib` for backtest parity, custom incremental updaters
for the hot path.

---

## 2. Market regime detection

A trade only makes sense in the right regime. The detector outputs a probability vector over
`{trending_up, trending_down, ranging, high_vol, low_vol, crisis}` each bar.

**Two-layer approach:**

1. **Rules baseline (always on, explainable):**
   - ADX > 25 + EMA alignment → trending (up/down by slope)
   - ADX < 20 + price inside Bollinger → ranging
   - ATR% > rolling 90th percentile → high_vol
   - extreme correlated cross-asset drawdown + vol spike → crisis
2. **ML overlay:** a Hidden Markov Model (and/or gradient-boosted classifier) trained on
   the feature set, smoothing transitions and capturing patterns rules miss. The final regime
   is a blend; on disagreement the system favors the **more conservative** regime.

The regime drives the **StrategyRouter** and the risk posture (crisis → preservation mode).

---

## 3. Strategy families

Each strategy is a pure function `(features, regime, context) -> Optional[Signal]`, declares
the regimes it's valid in (`strategies.regimes`), and is independently
backtested/promoted. Routing only activates strategies whose `regimes` contains the current
regime.

| Family | Edge thesis | Active in regime | Entry sketch | Exit sketch |
|--------|-------------|------------------|--------------|-------------|
| **Trend following** | Ride persistent moves | trending_up/down | Pullback to EMA21 in EMA alignment + MACD confirm | Trailing ATR stop, exit on EMA cross |
| **Momentum** | Strength continues short-term | trending, high_vol | ROC/RSI thrust + volume z-score breakout | Fixed R:R + trail after 1R |
| **Breakout** | Range expansion | ranging→high_vol transition | Close beyond consolidation range + volume confirm | Stop below range, target = range height ×k |
| **Mean reversion** | Overextension snaps back | ranging, low_vol | Price at Bollinger/Keltner extreme + RSI exhaustion + no opposing news | Target = mid-band; tight stop beyond extreme |
| **Scalping** | Microstructure edge | low_vol, ranging | Order-book imbalance + micro-price drift + tight spread | Few-tick target, hard time-stop |
| **Volatility** | Trade vol expansion/contraction | high_vol / vol regime shift | ATR squeeze release / vol breakout | Vol-normalized target & stop |

**Important for $10:** scalping and high-frequency mean reversion generate many small trades
where fees dominate. The cost gate (below + risk doc) will reject most of these at micro
size — by design. The system will *prefer* fewer, higher-conviction swing trades at small
account tiers and only enable scalping when equity and instrument economics support it.

---

## 4. Signal object

```python
@dataclass
class Signal:
    account_id: UUID
    instrument: Instrument
    strategy_id: UUID
    side: Side                # buy/sell
    regime: Regime
    entry_ref: Decimal        # intended entry
    stop_ref: Decimal         # strategy-defined invalidation
    tp_ref: Decimal | None    # optional target
    rationale: dict           # human-readable + raw feature contributions
    feature_snapshot: dict    # full inputs (audit/replay)
    ts: datetime
```

The strategy sets `stop_ref` from structure/ATR — this is what the risk manager uses to
convert a risk budget into a position size. **Strategies never size positions**; they only
say "here is the idea and where it's wrong." Sizing is centralized in the risk manager.

---

## 5. Confidence gating & multi-strategy arbitration

- Each candidate signal is scored 0–100 by the AI ensemble.
- **Threshold** is configurable per family/regime (e.g., trend ≥ 62, mean-reversion ≥ 70).
- If multiple strategies fire on the same instrument:
  - **Same direction:** confidence-weighted merge into one signal (does not stack size beyond risk cap).
  - **Opposite directions:** the lower-confidence signal is dropped; if within a small delta, **both are dropped** (no edge → no trade).
- Per-instrument and portfolio **correlation limits** prevent piling into correlated bets
  (e.g., BTC + ETH + a BTC-correlated alt all long).

---

## 6. Backtest → live promotion pipeline (no strategy goes live unproven)

```
research → backtest → walk_forward → paper → live
```

| Gate | Requirement to advance |
|------|------------------------|
| **Backtest** | Positive expectancy *after modeled fees + slippage*; Sharpe > target; max DD within budget; min trade count for significance |
| **Walk-forward** | Out-of-sample performance holds across rolling windows; no single period dominates; parameter stability |
| **Paper** | N weeks live-data paper trading matching backtest within tolerance; live slippage ≈ modeled |
| **Live** | Manual sign-off + starts at minimum size; auto-demotes if live metrics diverge from paper |

- **Backtesting engine:** event-driven, bar-and-tick, models per-instrument fees
  (`fee_bps_*`), spread, slippage, and `min_notional`. Vectorized for research, event-driven
  for fidelity. Walk-forward + purged k-fold cross-validation to avoid look-ahead and
  leakage.
- **Auto-demotion:** a live strategy whose rolling expectancy turns negative or whose live
  slippage exceeds modeled assumptions is automatically moved back to `paper` and stops
  trading real capital. Logged as a `risk_event`.

---

## 7. Why this is robust, not magic

- No strategy is trusted on its own — the AI score, regime gate, cost gate, and risk caps
  all have to agree.
- Everything is auditable and replayable from the stored feature snapshot.
- The default posture at the $10 tier is **highly selective**: few trades, high bar,
  costs respected. That is the only honest way to give a tiny account a chance to compound.
