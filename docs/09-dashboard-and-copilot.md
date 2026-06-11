# 09 · Dashboard UI & AI Copilot

## Design language

A **futuristic, institutional** feel — dark, dense, data-first, but legible.

- **Theme:** near-black canvas (`#0A0E14`), elevated panels (`#121823`), neon accents
  (teal `#28E0C8`, electric blue `#3D7BFF`), semantic colors (gain `#1FD18E`,
  loss `#FF5C7A`, warn amber). Subtle glassmorphism + soft glow on live values.
- **Type:** Inter / Geist for UI; a tabular-figures mono (JetBrains Mono) for all numbers so
  digits don't jitter as they tick.
- **Motion:** numbers count-animate on update; the equity line draws progressively; a faint
  pulse on the risk meter when limits approach. Respect `prefers-reduced-motion`.
- **Layout:** responsive 12-col grid; "command-center" multi-panel on desktop, stacked
  priority order on mobile (P&L → risk → positions → copilot).
- **Stack:** Next.js (App Router, RSC), TypeScript, TailwindCSS, shadcn/ui primitives,
  Recharts/visx for charts, lightweight-charts (TradingView) for price, Framer Motion,
  Zustand for client state, TanStack Query for REST, a typed WS client for live channels.

---

## Screen map

```
/                  Command Center (overview)
/portfolio         Positions, exposure, allocation, correlation
/trades            Trade history + signal log (incl. rejected, with reasons)
/strategies        Strategy roster, states, live vs backtest metrics, toggles
/markets           Heat map, regime, watchlists, price charts
/risk              Risk config, limits, drawdown gauges, events, KILL SWITCH
/models            Model registry, calibration, drift monitors
/copilot           Full-screen assistant (also docked everywhere)
/settings          Brokers, mode (paper/live), notifications
```

---

## Command Center widgets

| Widget | What it shows | Source |
|--------|---------------|--------|
| **Live P&L** | Today / total, realized + unrealized, % and $, sparkline | WS `equity.*` |
| **Equity curve** | Area chart vs starting equity; drawdown shaded; tier markers | `/equity-curve` + WS |
| **AI confidence gauge** | Latest/avg signal confidence; threshold line; per-strategy | WS `signals.*` |
| **Risk meter** | Composite 0–100: daily/weekly DD used, exposure, consecutive losses; turns amber→red near limits | WS `risk.*` + `/risk/config` |
| **Open positions** | Table: symbol, side, size, entry, live, unrealized, stop/TP, trailing, strategy | WS `positions.*` |
| **Market heat map** | Grid of instruments colored by % change, sized by relevance; overlay vol or AI-confidence mode | `/market/heatmap` |
| **Regime banner** | Current regime + probabilities; changes color/posture | WS `regime` |
| **Recent signals feed** | Executed + rejected with one-line reason (e.g., "rejected: EV<cost") | WS `signals.*` |
| **System status** | Mode (PAPER/LIVE badge), broker health, data freshness, kill-switch state | `/brokers`, WS `risk.*` |

The **PAPER/LIVE** badge is always visible and unmistakable (LIVE is red and confirmed).

### Portfolio analytics (/portfolio, /trades)
Sharpe, Sortino, Calmar, win rate, profit factor, expectancy, avg R, max drawdown,
exposure by asset class, correlation matrix heat map, per-strategy contribution, equity vs
benchmark. Filters by date/strategy/regime. Export CSV.

### Risk screen (/risk)
- Drawdown gauges (daily/weekly) with remaining budget.
- Editable, **range-bounded** controls for `risk_pct`, confidence thresholds, blackout rules.
- `risk_events` timeline.
- **EMERGENCY KILL SWITCH** — large, guarded (hold-to-confirm), scope account/global; plus
  one-click capital-preservation toggle.

---

## AI Copilot

A docked chat (slide-over on every screen, full page at `/copilot`) backed by the
`copilot` service: an LLM with **tool access + RAG over live platform state**. It is
**read/advisory by default**; any action it proposes (e.g., disable a strategy, flip
preservation) requires explicit human confirmation and goes through the same audited API.

### Capabilities

| Ask | How it answers |
|-----|----------------|
| **Explain this trade** | Pulls the `signals` row + `feature_snapshot` + SHAP contributions → plain-language rationale ("entered long: EMA alignment, RSI reset, volume thrust; confidence 71; risked 0.5%; stop below structure") |
| **Explain market conditions** | Current regime + key drivers, vol state, notable news/on-chain, what's enabled and why |
| **Suggest improvements** | Analyzes recent performance by strategy/regime; flags e.g. "mean-reversion underperforming in high_vol — consider raising its threshold" (suggestion only) |
| **Forecast scenarios** | Calls the scenario forecaster → probabilistic paths with explicit uncertainty; never stated as certainty |
| **Monitor risk** | Summarizes drawdown budget, exposure, correlation, proximity to limits; proactive alert if approaching a limit |

### Architecture

```
user → /copilot/chat (SSE stream)
        → Copilot service
            ├─ retrieves context (RAG): recent signals, positions, equity, risk events, docs
            ├─ tools (read-only): get_trade(id), get_portfolio(), get_risk_state(),
            │                     run_scenario(symbol), query_analytics(...)
            ├─ LLM composes grounded answer (cites the data it used)
            └─ proposed actions → returned as confirm-required cards (no auto-execution)
```

- **Grounding/guardrails:** answers must cite platform data; the model is instructed to add
  uncertainty and **never** give external financial advice or promises of returns. Out-of-scope
  asks are redirected. All actionable suggestions are gated behind human confirmation +
  the audited control API.
- **Memory:** per-account session history persisted; long-term preferences (e.g., "alert me
  if daily DD > 2%") stored and honored.
