# Autonomous AI Trading Platform

A fully automated, AI-driven trading platform engineered to **compound a small account**
(starting as low as $10) through disciplined risk management, cost-aware execution, and
high-probability, confidence-gated trade signals.

> **Stack:** Next.js + TypeScript (web) · Python + FastAPI (services) · PostgreSQL · Redis · Docker · AWS

---

## ⚠️ Important Disclaimers (read before doing anything)

1. **Not financial advice.** This is software. Markets carry risk of total loss.
2. **Defaults to PAPER trading.** Live mode must be explicitly enabled with a signed
   acknowledgement and a funded, API-keyed broker account.
3. **Small-account physics.** At $10, transaction costs (spread + fees + slippage) often
   exceed realistic per-trade edge. The risk engine **rejects any trade whose expected
   value after costs is not positive.** See [`docs/08-risk-management.md`](docs/08-risk-management.md).
4. **Promote only what you prove.** A strategy reaches `LIVE` only after passing
   backtest → walk-forward → paper-trading gates. See the promotion pipeline in
   [`docs/04-trading-engine.md`](docs/04-trading-engine.md).

---

## What this platform does

- Ingests **real-time market data, news, economic calendars, sentiment, and on-chain
  analytics** across **crypto, forex, stocks (fractional), and ETFs**.
- Runs an **AI Trading Engine** with multiple strategy families: trend following,
  scalping, momentum, breakout, mean reversion, volatility.
- Detects the **market regime** and routes capital to the strategies that historically
  perform in that regime.
- For every candidate trade, produces a **confidence score (0–100)** from a stacked model
  ensemble and only executes above a configurable threshold.
- Enforces **layered risk controls**: per-trade risk cap (0.5–1%), trailing stops,
  daily/weekly drawdown limits, capital-preservation mode, and an emergency kill switch.
- **Compounds automatically** — position sizes scale with equity, and the system
  graduates across capital tiers as the account grows.
- Ships a **futuristic institutional dashboard** and an **AI Copilot** chat assistant.

---

## Documentation map

| Doc | Contents |
|-----|----------|
| [`docs/01-architecture.md`](docs/01-architecture.md) | System architecture, components, data flow, infra topology |
| [`docs/02-database-design.md`](docs/02-database-design.md) | PostgreSQL schema, Redis usage, time-series strategy |
| [`docs/03-data-sources.md`](docs/03-data-sources.md) | Market data, news, econ calendar, sentiment, on-chain |
| [`docs/04-trading-engine.md`](docs/04-trading-engine.md) | Strategy families, regime detection, signal pipeline, promotion gates |
| [`docs/05-ai-models.md`](docs/05-ai-models.md) | Confidence scoring ensemble, sentiment/regime models, MLOps |
| [`docs/06-api-structure.md`](docs/06-api-structure.md) | REST + WebSocket API surface, contracts |
| [`docs/07-broker-integrations.md`](docs/07-broker-integrations.md) | Broker adapter abstraction, supported venues |
| [`docs/08-risk-management.md`](docs/08-risk-management.md) | Risk engine, small-account rules, compounding, cost model |
| [`docs/09-dashboard-and-copilot.md`](docs/09-dashboard-and-copilot.md) | Dashboard UI design + AI Copilot |
| [`docs/10-source-code-structure.md`](docs/10-source-code-structure.md) | Monorepo layout, conventions |
| [`docs/11-deployment-roadmap.md`](docs/11-deployment-roadmap.md) | Phased build & AWS deployment plan |

---

## Repository layout (high level)

```
ai-trading-platform/
├── apps/
│   ├── web/                 # Next.js dashboard + AI Copilot UI
│   └── api/                 # FastAPI gateway (auth, REST, WebSocket fan-out)
├── services/
│   ├── market_data/         # Ingestion + normalization + websocket feeds
│   ├── trading_engine/      # Strategies, regime detection, signal generation
│   ├── risk_manager/        # Position sizing, risk caps, kill switch
│   ├── execution/           # Broker adapters, order routing, OMS
│   ├── ai_models/           # Confidence scoring, sentiment, regime inference
│   └── copilot/             # LLM-backed assistant (RAG over platform state)
├── packages/
│   ├── shared-types/        # Shared TS types (generated from OpenAPI)
│   └── pyshared/            # Shared Python domain models & utils
├── infra/                   # Docker, docker-compose, Terraform (AWS), CI/CD
└── docs/                    # All design docs
```

See [`docs/10-source-code-structure.md`](docs/10-source-code-structure.md) for the full tree.

---

## Quick start (local, paper mode)

```bash
# 1. Copy env template and fill in API keys (use SANDBOX/paper keys)
cp .env.example .env

# 2. Boot infra + services
docker compose up -d --build

# 3. Web dashboard
#    http://localhost:3000
# 4. API docs (OpenAPI)
#    http://localhost:8000/docs
```

`TRADING_MODE=paper` is the default. Switching to `live` requires `LIVE_TRADING_ACK=true`
plus valid live broker credentials, and the risk engine still applies every guardrail.
