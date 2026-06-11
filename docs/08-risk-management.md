# 08 · Risk Management, Position Sizing & Compounding

> The risk manager is the **single most important component** and the only one allowed to
> authorize an order. Strategies and models *propose*; the risk manager *disposes*. If it is
> unavailable, the system trades nothing.

It runs as a singleton (hot-standby via Redis lock) so account-level limits are evaluated
against one authoritative state.

---

## The gauntlet — every signal passes all gates, in order

```
scored signal
   │
   ├─ 0. Pre-flight: account not halted? data fresh? broker healthy? mode matches?
   ├─ 1. Confidence gate:    confidence ≥ threshold(family, regime)?
   ├─ 2. News/event blackout: not within blackout window of high-impact event?
   ├─ 3. Exposure gate:      portfolio + correlation + per-instrument caps ok?
   ├─ 4. Drawdown gate:      daily/weekly DD budget remaining? not in preservation mode?
   ├─ 5. Position sizing:    compute qty from risk budget + stop distance
   ├─ 6. COST/EV gate:       expected value after fees+slippage+spread > 0?  ◄ critical at $10
   ├─ 7. Min-notional gate:  qty ≥ instrument.min_notional and ≥ lot_size?
   └─→ APPROVED → exec.order.new      (else logged to signals.decision = rejected_*)
```

Any failure logs a `signals` row with `decision='rejected_*'` and a reason — so the
dashboard/Copilot can explain *why nothing traded* (often more important than why it did).

---

## 1. Per-trade risk cap (0.5–1%)

Risk per trade `R$ = equity × risk_pct`, where `risk_pct ∈ [0.005, 0.01]`, lowered
automatically in higher volatility / lower capital tiers.

```
risk_dollars = equity * risk_pct
stop_distance = |entry_ref - stop_ref|          # price units, from the strategy
raw_qty = risk_dollars / stop_distance          # base sizing
qty = vol_adjust(raw_qty) capped by exposure & confidence scaling
```

So if you're stopped out, you lose ~`risk_pct` of equity — **not** a fixed dollar amount.
This is what makes compounding (and decompounding on losses) automatic and bounded.

## 2. Volatility-targeted & confidence-scaled sizing

```
vol_scalar      = target_vol / max(realized_vol, floor)     # size down when vol high
confidence_scalar = clamp((confidence - threshold) / (100 - threshold), 0.25, 1.0)
qty = base_qty * vol_scalar * confidence_scalar
```

- Higher conviction + calmer markets → larger (but still risk-capped) size.
- A trade barely over threshold gets a fraction of full size.

## 3. The cost / expected-value gate (why a $10 account survives)

This is the gate most retail bots ignore and why most blow up at small size.

```
expected_cost = spread_cost + entry_fee + exit_fee + expected_slippage
expected_edge = prob_win * avg_win - (1 - prob_win) * avg_loss      # in $
EV = expected_edge - expected_cost
REJECT if EV <= ev_min_margin            # require a positive cushion, not just >0
```

`fee_bps_taker/maker`, `tick_size`, `min_notional` come straight from `instruments`.
At $10, this gate will (correctly) reject most scalps and many micro trades — the platform
**waits for setups whose edge clears its costs**, which is the only mathematically sound
approach for a tiny account.

## 4. Stops, targets, trailing

| Mechanism | Behavior |
|-----------|----------|
| **Stop-loss** | Mandatory. Set from strategy `stop_ref` (structure/ATR). No naked positions ever. Attached at entry (OCO where the broker supports it). |
| **Take-profit** | Optional fixed target (R-multiple or structure). |
| **Trailing stop** | Activates after price moves ≥ `activation_R` (e.g., 1R); trails by ATR×k or a structure-based step. Updates `positions.stop_price`. |
| **Time stop** | Scalps/intraday exit if thesis hasn't played out within N bars (capital efficiency). |
| **Server-side + local** | Stops placed at broker *and* monitored locally; if the broker can't hold a native stop (some crypto/forex setups), the OMS enforces it. |

## 5. Drawdown limits & circuit breakers

| Limit | Default | Action when hit |
|-------|---------|-----------------|
| **Daily drawdown** | −3% of day-start equity | Stop opening new trades for the day; manage existing |
| **Weekly drawdown** | −7% of week-start equity | Halt new trades for the week; require manual or scheduled reset |
| **Per-trade max loss** | risk_pct (0.5–1%) | Enforced by stop sizing |
| **Consecutive losses** | e.g., 4 in a row | Cooldown + size reduction (half) until a win |
| **Crisis regime** | model-detected | Auto-enter capital-preservation mode |

Daily/weekly anchors stored in Redis (`daily_pnl:{acct}:{date}`) and Postgres
`equity_snapshots`; every fill updates them and re-checks limits.

## 6. Capital-preservation mode

Triggered by weekly DD breach, crisis regime, data/broker degradation, or reconciliation
drift. Behavior (configurable):
- No new entries.
- Tighten trailing stops on open positions (or flatten, if configured).
- Reduce `risk_pct` to floor (0.5%) and require higher confidence to resume.
- Auto-exit after a cooldown + a "regime normalized" confirmation, or wait for manual resume.

## 7. Emergency shutdown (kill switch)

- One signal `sys.control{type:kill}` broadcast on Redis to **all** services in <1s.
- Risk manager sets `accounts.is_halted = true`; execution **cancels all working orders**
  and (configurable) flattens positions; engine stops emitting signals.
- Triggers: manual (dashboard button / API), automated (catastrophic DD, repeated broker
  rejects, equity ledger/broker mismatch, model sanity violation), or infra (heartbeat loss).
- **Fail-safe default:** if the risk manager loses connectivity to its state store, it
  refuses all new orders rather than guessing.

---

## 8. Automatic compounding & capital tiers

Sizing is always a *percentage of current equity*, so wins increase the next trade's size
and losses decrease it — compounding is intrinsic, no rebalancing job required. On top of
that, **capital tiers** change *behavior* as the account grows:

| Tier | Equity range | Posture |
|------|--------------|---------|
| 0 | $10 – $50 | Crypto only (lowest min-notional), 0.5% risk, very high confidence bar, swing trades only, scalping disabled, max 1–2 concurrent positions |
| 1 | $50 – $250 | Add fractional stocks/ETFs (Alpaca), 0.5–0.75% risk, 2–3 positions |
| 2 | $250 – $2k | Add forex micro-lots, enable selective momentum/breakout, up to 4 positions |
| 3 | $2k – $25k | Full strategy set incl. controlled scalping, 0.75–1% risk, correlation-bucketed exposure |
| 4 | $25k+ | Multi-strategy portfolio, vol-parity allocation across families |

- **Promotion** is automatic when `equity` crosses a threshold and stays above it for a
  confirmation window (avoids flip-flapping). **Demotion** is faster than promotion (protect
  gains).
- **Profit ratchet (optional):** lock a % of realized profits into a "reserve" sub-balance
  that is excluded from risk sizing, so a hot streak can't be fully given back.

---

## 9. Worked example ($10 account, Tier 0)

```
equity = $10.00, risk_pct = 0.5%  → risk_dollars = $0.05
Signal: BTC/USDT long, entry 60,000, stop 59,400 (1% stop distance)
stop_distance = 600 → raw_qty = 0.05 / 600 = 0.0000833 BTC ($5.00 notional)

Cost check (taker 0.10% both sides):
  fees ≈ $5.00 * 0.001 * 2 = $0.010 ;  spread+slip est ≈ $0.008  → cost ≈ $0.018
Edge: assume prob_win 0.55, avg_win 1.5R ($0.075), avg_loss 1R ($0.05)
  expected_edge = 0.55*0.075 - 0.45*0.05 = $0.04125 - $0.0225 = $0.01875
  EV = 0.01875 - 0.018 = $0.00075  → barely positive → likely REJECTED (no cushion)
```

This is the honest reality the example is meant to teach: at $10, **most signals will be
rejected by the cost gate**, and that's the system working correctly. Meaningful, repeatable
edge has to clear costs *with margin* before a cent is risked. The platform's job is to find
those rare qualifying setups and compound them — patiently.
