# 11 · Deployment Roadmap

A phased plan that prioritizes **proving safety and edge before risking real money**. Each
phase has an explicit exit gate. Do not skip gates — that is how small accounts die.

---

## Phase 0 — Foundations (Weeks 1–2)
- Monorepo, CI (lint/type/test), docker-compose (Postgres+Timescale, Redis), `.env.example`.
- `pyshared` domain models, enums, Redis bus helpers, Decimal money utils.
- Alembic migrations implementing the schema in [`02-database-design.md`](02-database-design.md).
- **Exit gate:** `docker compose up` boots all stubs; health checks green; migrations apply.

## Phase 1 — Data backbone (Weeks 2–4)
- `market_data` connectors for **crypto first** (Binance/Coinbase) + Alpaca; normalization;
  publish to Streams; persist OHLCV; gap-fill/backfill.
- News + econ calendar + (optional) on-chain ingestion.
- **Exit gate:** continuous, gap-free normalized feeds for the starter instrument set;
  staleness monitoring alerts work.

## Phase 2 — Engine + backtester (Weeks 4–7)
- Feature calculators, regime detector (rules baseline first), strategy base + 2 families
  (trend, mean-reversion). Event-driven **backtester with full cost model**.
- **Exit gate:** reproducible backtests with fees/slippage; walk-forward harness runs;
  results stored and viewable.

## Phase 3 — Risk manager + paper execution (Weeks 6–9, overlaps)
- Full risk gauntlet (all gates), sizing, compounding tiers, circuit breakers, kill switch.
- `execution` OMS + **paper broker adapter** + Alpaca/crypto **sandbox** adapters.
- **Exit gate:** end-to-end paper loop (data → signal → score → risk → paper fill → ledger →
  dashboard); kill switch halts in <1s; reconciliation clean. Property tests prove risk caps
  and min-notional are never violated.

## Phase 4 — AI models (Weeks 8–12)
- Confidence ensemble (GBM baseline → add sequence model + meta-labeler), calibration,
  sentiment, regime ML overlay, scenario forecaster. Model registry + shadow mode.
- **Exit gate:** models calibrated (Brier/reliability acceptable); shadow scoring live;
  promotion pipeline operational.

## Phase 5 — Dashboard + Copilot (Weeks 10–14)
- Next.js command center, all widgets, WS live updates, risk screen + kill switch UI.
- Copilot service (RAG + read-only tools), confirm-gated actions.
- **Exit gate:** operator can monitor and control the system entirely from the UI in paper mode.

## Phase 6 — AWS productionization (Weeks 13–16)
- Terraform: VPC (private subnets), ECS Fargate services, RDS Postgres (multi-AZ) +
  Timescale, ElastiCache Redis (AOF), ALB, CloudFront+S3 for web, Secrets Manager, IAM
  least-privilege, CloudWatch + Prometheus/Grafana + OpenTelemetry, alerting (PagerDuty/Slack).
- Blue/green or rolling deploys; DB migrations gated in pipeline; autoscaling for
  `api`/`ai_models`/`copilot`; `risk_manager` singleton + standby.
- **Exit gate:** full paper system runs in AWS 24/7 with monitoring, alerting, backups,
  and tested disaster-recovery + kill switch.

## Phase 7 — Live readiness (only after sustained paper success)
- **Promotion criteria before any live capital:** strategies passed backtest → walk-forward →
  ≥ N weeks paper matching expectations; live slippage ≈ modeled; full audit/reconciliation
  trustworthy; legal/compliance review for your jurisdiction & brokers.
- Enable `live` for **one** crypto venue, Tier 0 ($10), 0.5% risk, single strategy, tightest
  limits. Signed `LIVE_TRADING_ACK`. Watch closely; auto-demote on divergence.
- Scale venues/strategies/tiers **only** as live results validate, per the capital-tier ladder.

---

## CI/CD pipeline

```
push → lint + type-check → unit + property tests → backtest regression
     → build images → deploy to staging (paper) → e2e paper smoke test
     → manual approval → deploy prod (paper)        [live flags stay off by default]
```

- Migrations run as a gated step with rollback plan.
- Secrets only via Secrets Manager; no secrets in CI logs.
- Every deploy tagged; instant rollback to previous task definition.

## Operational guardrails (prod)

- **SLOs:** data freshness, decision latency, order-ack success, reconciliation drift = 0.
- **Alerts:** DD-limit approach, kill-switch fired, broker unhealthy, model drift, ledger
  mismatch, equity anomaly.
- **Runbooks:** kill-switch procedure, broker outage, data-vendor outage, preservation-mode
  entry/exit, DR failover.
- **Cost monitoring:** API/data vendor spend (matters at small AUM) + AWS spend dashboards.

---

## Compliance & legal (do not skip)

- Automated trading, market-data redistribution, and crypto/forex/securities handling are
  **regulated** and vary by jurisdiction. Review broker ToS, data-vendor licensing, and local
  law before live trading. This platform is a tool; **you** are responsible for compliant,
  lawful use. Keep it in paper mode until that review is done.
