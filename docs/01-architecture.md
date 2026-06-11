# 01 · System Architecture

## Design principles

1. **Safety first.** Every order passes through the risk engine. There is no code path that
   places an order without a risk check. The kill switch can halt the whole system in <1s.
2. **Event-driven core.** Services communicate over Redis Streams (low latency, replayable)
   for the hot path and Postgres for durable state. This decouples ingestion, decision,
   and execution so any one can fail without corrupting the others.
3. **Cost-aware.** Expected transaction cost is a first-class input to every decision,
   not an afterthought. Critical for a $10 account.
4. **Deterministic & replayable.** Every decision logs its full input snapshot
   (features, model version, config) so any trade can be reconstructed and audited.
5. **Mode isolation.** `paper` and `live` modes use the same code, different broker
   adapters and separate ledgers. You cannot accidentally cross them.

---

## Component overview

```
                                   ┌─────────────────────────────────────────┐
                                   │             EXTERNAL SOURCES             │
                                   │  Exchanges · Brokers · News · Econ Cal · │
                                   │  Sentiment APIs · On-chain providers     │
                                   └───────────────┬─────────────────────────┘
                                                   │ (REST / WS / webhooks)
                                                   ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                                  MARKET DATA SERVICE                                    │
│  - Connectors per venue           - Normalization to canonical OHLCV/tick/orderbook    │
│  - Dedup + gap-fill               - Publishes to Redis Streams: md.{asset}.{tf}         │
│  - Persists candles → TimescaleDB - News/sentiment/onchain → Redis: feat.* + Postgres  │
└───────────────┬────────────────────────────────────────────────────────────────────────┘
                │ md.* / feat.*
                ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                                  TRADING ENGINE                                         │
│  ┌──────────────┐   ┌───────────────────┐   ┌───────────────────────────────────────┐ │
│  │ Feature Calc │ → │ Regime Detector   │ → │ Strategy Router                       │ │
│  │ (indicators, │   │ (HMM / classifier)│   │ activates strategy families per regime│ │
│  │  vol, micro) │   └───────────────────┘   └──────────────┬────────────────────────┘ │
│  └──────────────┘                                          ▼                            │
│                                            ┌───────────────────────────────┐            │
│                                            │ Strategy Workers (per family) │            │
│                                            │ emit candidate Signals        │            │
│                                            └───────────────┬───────────────┘            │
└────────────────────────────────────────────────────────────┼──────────────────────────┘
                                                              │ raw signals → ai.score.req
                                                              ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                                  AI MODELS SERVICE                                       │
│  - Confidence scoring ensemble (gradient-boosted + sequence model + meta-labeler)       │
│  - News/sentiment scoring · Regime probabilities · Scenario forecaster                  │
│  - Returns confidence 0–100 + calibrated probability + expected R                       │
└───────────────┬────────────────────────────────────────────────────────────────────────┘
                │ scored signals
                ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                                  RISK MANAGER                                            │
│  - Confidence threshold gate      - Position sizing (fractional/vol-targeted)           │
│  - Per-trade risk cap 0.5–1%      - Cost-vs-edge gate (reject if EV<0 after fees)        │
│  - Daily/weekly DD limits         - Exposure & correlation limits                       │
│  - Capital-preservation mode      - EMERGENCY KILL SWITCH                                │
└───────────────┬────────────────────────────────────────────────────────────────────────┘
                │ approved orders → exec.order.new
                ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                                  EXECUTION SERVICE (OMS)                                 │
│  - Broker adapter registry        - Order lifecycle state machine                       │
│  - Smart order placement          - SL/TP/trailing attachment                           │
│  - Fill reconciliation            - Idempotent retries, partial fills                   │
└───────────────┬────────────────────────────────────────────────────────────────────────┘
                │ fills / positions → Postgres + Redis pub
                ▼
┌──────────────────────────────┐     ┌──────────────────────────────────────────────────┐
│        API GATEWAY (FastAPI) │◀────│  COPILOT SERVICE (LLM + RAG over platform state)  │
│  REST + WebSocket fan-out    │     └──────────────────────────────────────────────────┘
└───────────────┬──────────────┘
                │ WS + REST
                ▼
┌──────────────────────────────┐
│   WEB DASHBOARD (Next.js)    │
│   P&L · equity curve · risk  │
│   meter · heatmaps · copilot │
└──────────────────────────────┘
```

---

## Service responsibilities

| Service | Language | Responsibility | Scaling unit |
|---------|----------|----------------|--------------|
| `market_data` | Python | Ingest, normalize, persist, publish feeds | Per venue/asset-class |
| `trading_engine` | Python | Features, regime, strategies, signal generation | Per strategy family |
| `ai_models` | Python | Inference for confidence/sentiment/regime | GPU/CPU pool, autoscale |
| `risk_manager` | Python | Sizing + all guardrails (single source of truth) | Singleton + hot standby |
| `execution` | Python | OMS, broker adapters, fills | Per broker connection |
| `copilot` | Python | LLM assistant with tool/RAG access | Stateless, autoscale |
| `api` | Python/FastAPI | Auth, REST, WS gateway | Stateless, autoscale |
| `web` | TS/Next.js | Dashboard + copilot UI | CDN/edge + SSR |

**Why `risk_manager` is a singleton:** account-level limits (daily DD, total exposure)
require a single authoritative view of state. It runs as one active instance with a
hot standby (leader election via Redis lock) to avoid race conditions on the equity ledger.

---

## Hot path latency budget (scalping-capable)

| Stage | Target |
|-------|--------|
| Tick → normalized feature | < 20 ms |
| Feature → signal | < 30 ms |
| Signal → confidence score | < 50 ms (cached models) |
| Risk check → order intent | < 10 ms |
| Order → broker ack | venue-bound (50–300 ms) |
| **Total decision (excl. broker)** | **< ~110 ms** |

For true HFT this is too slow; this platform targets **sub-second discretionary-style
automation**, not microsecond market-making. That is the realistic envelope for retail
broker APIs anyway.

---

## Messaging contracts (Redis Streams)

| Stream | Producer | Consumer | Payload |
|--------|----------|----------|---------|
| `md.{symbol}.{tf}` | market_data | engine | OHLCV bar closed |
| `md.tick.{symbol}` | market_data | engine | tick/quote |
| `feat.news.{symbol}` | market_data | engine, ai | news + raw sentiment |
| `feat.onchain.{symbol}` | market_data | engine, ai | on-chain metrics |
| `ai.score.req` | engine | ai_models | candidate signal + feature snapshot |
| `ai.score.res` | ai_models | risk_manager | scored signal |
| `exec.order.new` | risk_manager | execution | approved order intent |
| `exec.fill` | execution | risk_manager, api | fill event |
| `sys.control` | api/risk | ALL | kill switch / mode change |

All streams use consumer groups for at-least-once delivery + replay. Every message carries
`trace_id`, `mode` (`paper`/`live`), `schema_version`.

---

## Infrastructure topology (AWS)

```
Route53 ──> CloudFront ──> S3 (static)        [web assets]
                       └──> ALB ──> ECS Fargate: api (autoscale 2..N)
                                       │
        ┌──────────────────────────────┴───────────────────────────────┐
        │  ECS Fargate cluster (private subnets)                        │
        │  trading_engine · ai_models · risk_manager · execution        │
        │  market_data · copilot                                        │
        └───────────────┬─────────────────────────┬─────────────────────┘
                        │                          │
              ElastiCache (Redis)         RDS PostgreSQL + Timescale
              streams + cache + locks     durable state, time-series
                        │
                  Secrets Manager (broker keys, encrypted, rotated)
                        │
        CloudWatch + Prometheus/Grafana + OpenTelemetry traces
```

- **Network mode:** trading services run in private subnets; only `api` is exposed via ALB.
- **Secrets:** broker API keys live in AWS Secrets Manager, never in env files in prod;
  fetched at boot with least-privilege IAM roles.
- **Disaster:** RDS multi-AZ + automated snapshots; Redis with AOF persistence for stream
  replay. On region failure, fail to capital-preservation mode (flatten or hold, configurable).

See [`docs/11-deployment-roadmap.md`](11-deployment-roadmap.md) for the phased rollout.
