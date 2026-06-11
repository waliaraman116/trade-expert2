# 05 · AI Model Architecture

The "AI" in this platform is a set of **specialized, individually-validated models**, not a
single black box. Each has a job, a versioned artifact in the model registry
(`model_versions`), and measurable quality metrics. Predictions are **calibrated** so a
"70% confidence" actually wins ~70% of the time.

```
                    ┌──────────────────────────────────────────────┐
 candidate signal → │            CONFIDENCE ENSEMBLE                 │ → confidence 0–100
   + features       │  (meta-model over base learners + context)    │   + prob_win (calibrated)
                    └──────────────────────────────────────────────┘   + expected_R
       ▲                         ▲              ▲             ▲
       │                         │              │             │
  Regime model           Sentiment/News    Volatility     Microstructure
  (HMM + GBM)            model (FinBERT)    forecaster      model (scalp)
```

---

## 1. Confidence scoring ensemble (the core)

**Goal:** given a candidate signal + full feature snapshot, output a calibrated probability
the trade hits its target before its stop, and an expected R multiple. Confidence = function
of (probability, expected R, model agreement).

**Stacked architecture:**

| Layer | Model | Role |
|-------|-------|------|
| Base 1 | Gradient-boosted trees (XGBoost/LightGBM) | Tabular features → P(win). Strong baseline, fast, explainable via SHAP |
| Base 2 | Temporal model (1D-CNN / small Transformer / LSTM) | Sequence of recent bars/order-flow → directional probability |
| Base 3 | Logistic / rules prior | Interpretable anchor; guards against ensemble drift |
| Meta | **Meta-labeler** (López de Prado style) | Takes base outputs + regime + sentiment + cost estimate → final calibrated P(win) and sizing confidence |

- **Labeling:** triple-barrier method (take-profit / stop-loss / time barrier) defines the
  target; meta-labeling decides *whether to act* on a primary signal, which is exactly the
  "should I take this trade" question.
- **Calibration:** isotonic / Platt scaling on a held-out set; monitored with reliability
  diagrams + Brier score. A miscalibrated model is auto-flagged and not promoted.
- **Expected value:** `EV = P(win)·avg_win − (1−P(win))·avg_loss − expected_cost`.
  Confidence surfaced to the UI is a monotone transform of EV-adjusted probability into 0–100.

**Explainability:** SHAP values per prediction are stored in `feature_snapshot.contributions`
so the Copilot and dashboard can say *why* (e.g., "+RSI divergence, +volume thrust,
−elevated spread").

---

## 2. Regime model

- **HMM** over volatility/return features for smooth latent-state transitions, plus a
  **gradient-boosted classifier** for sharper boundaries; blended (see
  [`04-trading-engine.md`](04-trading-engine.md)). Outputs a probability vector consumed by
  the router and as a feature into the confidence ensemble.

## 3. News / sentiment model

- **FinBERT-class transformer** (finance-tuned) for headline/article sentiment → `[-1,1]`.
- A lightweight **impact classifier** estimates market impact (0–1) from source, recency,
  entity, and surprise vs. econ-calendar expectation.
- Output feeds both the feature set and the risk manager's news-blackout logic.

## 4. Volatility forecaster

- **GARCH / EWMA** baseline + ML residual model to forecast short-horizon realized vol.
- Used for vol-targeted position sizing and the volatility strategy family.

## 5. Scenario forecaster (for the Copilot)

- Monte Carlo / quantile model producing distribution of outcomes (e.g., "if BTC breaks
  resistance, P50/P90 paths over next 24h") for the "forecast possible scenarios" feature.
  Clearly labeled as **probabilistic, not predictive certainty.**

---

## 6. Training data & feature store

- Historical OHLCV (from `ohlcv_bars`), order-book snapshots, news, on-chain — all
  point-in-time correct (**no look-ahead**).
- **Feature store** ensures the *exact same* feature code runs in backtest, training, and
  live (offline/online parity) — the #1 source of "great backtest, terrible live."
- Splits use **purged, embargoed walk-forward** CV to prevent leakage across overlapping
  label windows.

---

## 7. MLOps lifecycle

```
data → features → train → validate(calibration, walk-forward) → register(model_versions)
     → shadow (score live, don't trade) → canary (small size) → active → monitor → retire
```

- **Registry:** every model version stored in S3 with metrics in Postgres; `is_active`
  flips behind a feature flag.
- **Shadow mode:** new model scores live signals alongside the active one; promoted only if
  it beats incumbent on live-forward data.
- **Drift monitoring:** input drift (population stability index) + output drift +
  calibration decay → auto-alert and optional auto-rollback.
- **Retraining cadence:** scheduled + triggered by drift. All retrains reproducible
  (data hash + code hash + seed pinned).

---

## 8. Honest limitations

- Markets are non-stationary and largely efficient; edges are small, decay, and are easily
  erased by costs. These models reduce uncertainty marginally — they do not predict the
  future. The platform's value is **discipline and risk control**, with ML as a filter, not
  a crystal ball. This framing is enforced in code by the cost/EV gate: if the model isn't
  confident enough to beat costs, **no trade**.
