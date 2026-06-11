# 06 · API Structure

The FastAPI gateway is the only public surface. It handles auth, exposes REST for
state/control, and a WebSocket for live streaming to the dashboard. Internal services talk
over Redis Streams (see [`01-architecture.md`](01-architecture.md)), **not** through this API.

- **Auth:** JWT access + refresh; broker keys never traverse the client. Live-trading
  control endpoints require re-auth + `LIVE_TRADING_ACK`.
- **Versioning:** prefix `/api/v1`. OpenAPI auto-generated at `/docs`; TS client types are
  generated from the OpenAPI schema into `packages/shared-types`.
- **Conventions:** snake_case JSON, RFC3339 UTC timestamps, money as decimal strings,
  cursor pagination (`?cursor=&limit=`), idempotency keys on all mutations.

---

## REST surface (v1)

### Auth
```
POST   /api/v1/auth/login              → {access, refresh}
POST   /api/v1/auth/refresh
POST   /api/v1/auth/logout
```

### Accounts & portfolio
```
GET    /api/v1/accounts                       list accounts (paper/live)
GET    /api/v1/accounts/{id}                  equity, cash, tier, mode, halted, preservation
GET    /api/v1/accounts/{id}/equity-curve     ?from=&to=&interval=  → equity_snapshots
GET    /api/v1/accounts/{id}/pnl              realized/unrealized, daily/weekly, by-strategy
GET    /api/v1/accounts/{id}/analytics        Sharpe, Sortino, win-rate, profit factor, max DD, expectancy
GET    /api/v1/accounts/{id}/positions        open positions + live unrealized
GET    /api/v1/accounts/{id}/exposure         per-asset-class, correlation buckets, heat map data
```

### Trades, orders, signals
```
GET    /api/v1/orders            ?status=&from=&cursor=
GET    /api/v1/orders/{id}
GET    /api/v1/trades            closed positions w/ pnl, R-multiple, strategy, regime
GET    /api/v1/signals           ?decision=executed|rejected_* (transparency on what was skipped & why)
GET    /api/v1/signals/{id}      full feature_snapshot + SHAP contributions (the "why")
```

### Strategies & models
```
GET    /api/v1/strategies                    list + state (research..live) + live metrics
PATCH  /api/v1/strategies/{id}               enable/disable, tweak params (audited)
POST   /api/v1/strategies/{id}/backtest      kick off a backtest job → job_id
GET    /api/v1/backtests/{job_id}            status + results (equity curve, metrics, trades)
GET    /api/v1/models                        registry: versions, metrics, active flag
POST   /api/v1/models/{id}/activate          promote a model version (audited)
```

### Risk & control  (sensitive — extra auth)
```
GET    /api/v1/risk/config                    risk_pct, thresholds, DD limits, blackout rules
PATCH  /api/v1/risk/config                    update guardrails (audited, bounded ranges)
GET    /api/v1/risk/events                    risk_events feed
POST   /api/v1/control/kill-switch            {scope: account|global}  → emergency halt
POST   /api/v1/control/resume                 clear halt / exit preservation (requires confirm)
POST   /api/v1/control/mode                   switch paper↔live (requires LIVE_TRADING_ACK)
POST   /api/v1/control/preservation           force capital-preservation on/off
```

### Markets & data
```
GET    /api/v1/instruments                    ?asset_class=&venue=
GET    /api/v1/market/ohlcv                    ?symbol=&tf=&from=&to=
GET    /api/v1/market/regime                   current regime + probabilities
GET    /api/v1/market/heatmap                  per-symbol change/vol/confidence grid
GET    /api/v1/news                            ?symbol=  recent scored news
```

### Brokers
```
GET    /api/v1/brokers                         configured connections + health
POST   /api/v1/brokers                          add connection (stores secret_ref only)
DELETE /api/v1/brokers/{id}
POST   /api/v1/brokers/{id}/test               connectivity + balance check
```

### Copilot
```
POST   /api/v1/copilot/chat                    {messages[], account_id} → streamed answer (SSE)
GET    /api/v1/copilot/sessions/{id}
```

---

## WebSocket (live dashboard)

```
WS /api/v1/stream?token=JWT
```

Client subscribes to channels; server fans out from Redis pub/sub:

| Channel | Payload |
|---------|---------|
| `equity.{account_id}` | equity, cash, unrealized, drawdown_pct (on every fill / N s tick) |
| `positions.{account_id}` | open position deltas, live unrealized |
| `signals.{account_id}` | new signals incl. rejections (with reason) |
| `fills.{account_id}` | fill events |
| `risk.{account_id}` | risk_events, preservation/halt state changes |
| `regime` | regime transitions |
| `heatmap` | periodic market heat-map snapshot |

Messages: `{channel, type, data, ts, trace_id}`. Heartbeat ping every 15s; client
auto-resubscribes on reconnect and backfills via REST.

---

## Error & idempotency model

```json
{ "error": { "code": "RISK_REJECTED", "message": "EV below margin after costs",
             "details": {"ev": "0.0007", "min_margin": "0.01"}, "trace_id": "..." } }
```

- Standard codes: `UNAUTHENTICATED`, `FORBIDDEN`, `VALIDATION`, `RISK_REJECTED`,
  `BROKER_ERROR`, `RATE_LIMITED`, `CONFLICT`, `HALTED`.
- All POST/PATCH accept `Idempotency-Key`; replays return the original result.
- Rate limiting per user + per broker (Redis sliding window).
