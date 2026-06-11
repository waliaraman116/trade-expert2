# 10 · Source Code Structure

A **monorepo** (pnpm workspaces for TS, uv/poetry for Python) so shared types and contracts
stay in sync. One repo, many deployables.

```
ai-trading-platform/
├── apps/
│   ├── web/                            # Next.js dashboard + Copilot UI
│   │   ├── app/                        # App Router routes (/, /portfolio, /risk, /copilot…)
│   │   ├── components/                 # widgets: EquityCurve, RiskMeter, ConfidenceGauge, HeatMap…
│   │   ├── lib/                        # api client, ws client, formatters
│   │   ├── store/                      # Zustand stores (live state)
│   │   └── package.json
│   └── api/                            # FastAPI gateway
│       ├── app/
│       │   ├── main.py                 # app factory, middleware, OpenAPI
│       │   ├── routers/                # auth, accounts, orders, signals, risk, brokers, copilot, market
│       │   ├── ws/                     # websocket gateway + Redis fan-out
│       │   ├── auth/                   # JWT, deps, live-trading guard
│       │   └── schemas/                # pydantic request/response models
│       └── pyproject.toml
│
├── services/                           # internal Python services (no public HTTP)
│   ├── market_data/
│   │   ├── connectors/                 # binance.py, alpaca.py, oanda.py, news.py, onchain.py
│   │   ├── normalizer.py               # → canonical Tick/Bar/Quote
│   │   ├── publisher.py                # → Redis Streams + Postgres
│   │   └── main.py
│   ├── trading_engine/
│   │   ├── features/                   # indicators, microstructure, context (incremental)
│   │   ├── regime/                     # rules + HMM/GBM blend
│   │   ├── strategies/                 # base.py + trend.py, scalp.py, momentum.py,
│   │   │                               #   breakout.py, mean_reversion.py, volatility.py
│   │   ├── router.py                   # regime → active strategies → arbitration
│   │   ├── backtest/                   # event-driven engine, walk-forward, cost model
│   │   └── main.py
│   ├── ai_models/
│   │   ├── confidence/                 # base learners + meta-labeler + calibration
│   │   ├── sentiment/                  # FinBERT inference
│   │   ├── regime_model/               # HMM/GBM
│   │   ├── volatility/                 # GARCH/EWMA + scenario forecaster
│   │   ├── registry.py                 # model_versions load/activate, shadow/canary
│   │   └── main.py
│   ├── risk_manager/
│   │   ├── gates/                      # confidence, blackout, exposure, drawdown, cost_ev, min_notional
│   │   ├── sizing.py                   # risk-cap + vol-target + confidence scaling
│   │   ├── compounding.py              # tiers, promotion/demotion, profit ratchet
│   │   ├── circuit_breakers.py         # DD limits, preservation, kill switch
│   │   ├── leader.py                   # Redis-lock leader election
│   │   └── main.py
│   ├── execution/
│   │   ├── brokers/                    # base.py (BrokerAdapter) + alpaca.py, binance.py,
│   │   │                               #   coinbase.py, oanda.py, paper.py
│   │   ├── oms.py                      # order lifecycle state machine, idempotency
│   │   ├── stops.py                    # native OCO vs local SL/TP/trailing manager
│   │   ├── reconcile.py                # broker vs ledger diff
│   │   └── main.py
│   └── copilot/
│       ├── tools/                      # read-only: get_trade, get_portfolio, get_risk_state, run_scenario
│       ├── rag.py                      # context retrieval over platform state + docs
│       ├── agent.py                    # LLM orchestration, guardrails, confirm-gated actions
│       └── main.py
│
├── packages/
│   ├── shared-types/                   # TS types generated from OpenAPI (web consumes)
│   └── pyshared/
│       ├── domain/                     # dataclasses/pydantic: Signal, Order, Position, Instrument…
│       ├── enums.py                    # mirrors DB enums
│       ├── bus.py                      # Redis Streams helpers (publish/consume groups)
│       ├── db.py                       # SQLAlchemy models + session
│       ├── money.py                    # Decimal helpers (never float)
│       └── config.py                   # settings, TRADING_MODE, feature flags
│
├── infra/
│   ├── docker/                         # per-service Dockerfiles
│   ├── docker-compose.yml              # local: postgres+timescale, redis, all services, web
│   ├── terraform/                      # AWS: VPC, ECS, RDS, ElastiCache, ALB, Secrets, CloudWatch
│   ├── migrations/                     # Alembic migrations (schema from doc 02)
│   └── github-actions/                 # CI/CD workflows
│
├── docs/                               # all design docs (this folder)
├── .env.example
├── pnpm-workspace.yaml
├── pyproject.toml                      # root tool config (ruff, mypy, pytest)
└── README.md
```

## Conventions

- **Single source of truth for contracts:** Postgres enums ↔ `pyshared/enums.py` ↔ OpenAPI ↔
  `packages/shared-types`. Generated, not hand-copied.
- **Money:** `Decimal` everywhere in Python, decimal strings over the wire, `NUMERIC` in DB.
  Floats are banned in money paths (lint rule).
- **No order without risk:** execution only consumes `exec.order.new`, which only the risk
  manager produces. Enforced by topology, not convention.
- **Mode isolation:** `TRADING_MODE` + separate broker adapters (`paper.py`) + per-mode
  accounts; live requires `LIVE_TRADING_ACK`.
- **Testing:** unit (gates, sizing, OMS state machine), property tests (sizing never exceeds
  risk cap; never emits sub-min_notional orders), broker adapter conformance suite,
  backtest regression, end-to-end paper-trade smoke test in CI.
- **Quality:** ruff + mypy (py), eslint + tsc (ts), pre-commit hooks, conventional commits.
