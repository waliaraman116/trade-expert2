# 02 · Database Design

Two stores, each for what it's best at:

- **PostgreSQL (+ TimescaleDB extension)** — durable system of record: accounts, orders,
  trades, positions, signals, model registry, audit. Timescale hypertables for OHLCV and
  metrics time-series.
- **Redis** — hot path: Streams (messaging), feature cache, rate limiting, distributed
  locks (risk_manager leader election), live position snapshots for the dashboard.

All money is stored as `NUMERIC(38, 18)` (never floats). All timestamps are `TIMESTAMPTZ`
in UTC. Enums are Postgres native enums.

---

## Entity-relationship overview

```
users ──1:N── accounts ──1:N── positions
                  │              
                  ├──1:N── orders ──1:N── fills
                  │           │
                  │           └──N:1── signals ──N:1── strategies
                  │
                  ├──1:N── equity_snapshots
                  ├──1:N── risk_events
                  └──1:N── ledger_entries

instruments ──1:N── ohlcv_bars (hypertable)
instruments ──1:N── orders / positions / signals

strategies ──1:N── signals
model_versions ──1:N── signals (which model scored it)
news_items ──N:M── instruments (via news_instrument)
```

---

## Core tables (DDL sketch)

```sql
-- ───────────────────────── enums ─────────────────────────
CREATE TYPE asset_class   AS ENUM ('crypto','forex','stock','etf');
CREATE TYPE trade_mode    AS ENUM ('paper','live');
CREATE TYPE order_side    AS ENUM ('buy','sell');
CREATE TYPE order_type    AS ENUM ('market','limit','stop','stop_limit');
CREATE TYPE order_status  AS ENUM ('pending','submitted','partial','filled','cancelled','rejected','expired');
CREATE TYPE position_status AS ENUM ('open','closed');
CREATE TYPE strategy_family AS ENUM ('trend','scalp','momentum','breakout','mean_reversion','volatility');
CREATE TYPE strategy_state AS ENUM ('research','backtest','walk_forward','paper','live','disabled');
CREATE TYPE market_regime  AS ENUM ('trending_up','trending_down','ranging','high_vol','low_vol','crisis');

-- ───────────────────────── identity / accounts ─────────────────────────
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         CITEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'owner',
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE accounts (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id),
  mode            trade_mode NOT NULL DEFAULT 'paper',
  base_currency   TEXT NOT NULL DEFAULT 'USD',
  starting_equity NUMERIC(38,18) NOT NULL,      -- e.g. 10.00
  cash            NUMERIC(38,18) NOT NULL,
  equity          NUMERIC(38,18) NOT NULL,      -- cash + unrealized PnL
  capital_tier    SMALLINT NOT NULL DEFAULT 0,  -- see compounding tiers
  preservation_mode BOOLEAN NOT NULL DEFAULT false,
  is_halted       BOOLEAN NOT NULL DEFAULT false, -- kill switch
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, mode)
);

-- Broker credentials are NOT stored here in plaintext; only a reference to a
-- Secrets Manager ARN / vault key. The secret holds the actual API key/secret.
CREATE TABLE broker_connections (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id),
  broker        TEXT NOT NULL,                 -- 'alpaca','binance','oanda',...
  secret_ref    TEXT NOT NULL,                 -- vault/secrets-manager key, never the raw key
  asset_classes asset_class[] NOT NULL,
  is_active     BOOLEAN NOT NULL DEFAULT true,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ───────────────────────── instruments / market data ─────────────────────────
CREATE TABLE instruments (
  id           BIGSERIAL PRIMARY KEY,
  symbol       TEXT NOT NULL,                  -- canonical, e.g. 'BTC/USDT','EUR/USD','AAPL'
  asset_class  asset_class NOT NULL,
  venue        TEXT NOT NULL,                  -- exchange/broker the symbol trades on
  tick_size    NUMERIC(38,18) NOT NULL,
  lot_size     NUMERIC(38,18) NOT NULL,        -- min increment (micro-lot / fractional)
  min_notional NUMERIC(38,18) NOT NULL,        -- min order value (critical for $10)
  fee_bps_taker NUMERIC(10,4) NOT NULL,        -- cost model inputs
  fee_bps_maker NUMERIC(10,4) NOT NULL,
  is_fractional BOOLEAN NOT NULL DEFAULT true,
  is_active    BOOLEAN NOT NULL DEFAULT true,
  UNIQUE (symbol, venue)
);

-- TimescaleDB hypertable
CREATE TABLE ohlcv_bars (
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  tf            TEXT NOT NULL,                 -- '1m','5m','1h','1d'
  ts            TIMESTAMPTZ NOT NULL,
  open  NUMERIC(38,18) NOT NULL,
  high  NUMERIC(38,18) NOT NULL,
  low   NUMERIC(38,18) NOT NULL,
  close NUMERIC(38,18) NOT NULL,
  volume NUMERIC(38,18) NOT NULL,
  PRIMARY KEY (instrument_id, tf, ts)
);
SELECT create_hypertable('ohlcv_bars', 'ts', chunk_time_interval => INTERVAL '7 days');
-- Continuous aggregates roll 1m → 5m/1h; compression on chunks older than 7d.

-- ───────────────────────── strategies / models ─────────────────────────
CREATE TABLE strategies (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name        TEXT UNIQUE NOT NULL,
  family      strategy_family NOT NULL,
  state       strategy_state NOT NULL DEFAULT 'research',
  params      JSONB NOT NULL DEFAULT '{}',
  regimes     market_regime[] NOT NULL,        -- regimes this strategy is enabled in
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE model_versions (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name        TEXT NOT NULL,                   -- 'confidence_ensemble','sentiment','regime'
  version     TEXT NOT NULL,
  artifact_uri TEXT NOT NULL,                  -- S3 path
  metrics     JSONB NOT NULL DEFAULT '{}',     -- auc, brier, calibration
  is_active   BOOLEAN NOT NULL DEFAULT false,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (name, version)
);

-- ───────────────────────── signals → orders → fills ─────────────────────────
CREATE TABLE signals (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id),
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  strategy_id   UUID NOT NULL REFERENCES strategies(id),
  model_version_id UUID REFERENCES model_versions(id),
  side          order_side NOT NULL,
  regime        market_regime NOT NULL,
  confidence    NUMERIC(5,2) NOT NULL,         -- 0..100
  prob_win      NUMERIC(6,5),                  -- calibrated probability
  expected_r    NUMERIC(10,4),                 -- expected reward in R multiples
  feature_snapshot JSONB NOT NULL,             -- full inputs for audit/replay
  entry_ref     NUMERIC(38,18),
  stop_ref      NUMERIC(38,18),
  tp_ref        NUMERIC(38,18),
  decision      TEXT NOT NULL,                 -- 'executed','rejected_confidence','rejected_cost','rejected_risk'
  reject_reason TEXT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON signals (account_id, created_at DESC);

CREATE TABLE orders (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id),
  signal_id     UUID REFERENCES signals(id),
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  broker_order_id TEXT,                         -- venue id, null until acked
  side          order_side NOT NULL,
  type          order_type NOT NULL,
  qty           NUMERIC(38,18) NOT NULL,
  limit_price   NUMERIC(38,18),
  stop_price    NUMERIC(38,18),
  status        order_status NOT NULL DEFAULT 'pending',
  mode          trade_mode NOT NULL,
  idempotency_key TEXT UNIQUE NOT NULL,         -- prevents duplicate sends
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON orders (account_id, status);

CREATE TABLE fills (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id    UUID NOT NULL REFERENCES orders(id),
  qty         NUMERIC(38,18) NOT NULL,
  price       NUMERIC(38,18) NOT NULL,
  fee         NUMERIC(38,18) NOT NULL,
  filled_at   TIMESTAMPTZ NOT NULL,
  broker_fill_id TEXT
);

CREATE TABLE positions (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id),
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  side          order_side NOT NULL,
  qty           NUMERIC(38,18) NOT NULL,
  avg_entry     NUMERIC(38,18) NOT NULL,
  stop_price    NUMERIC(38,18),                -- current (trailing) stop
  tp_price      NUMERIC(38,18),
  realized_pnl  NUMERIC(38,18) NOT NULL DEFAULT 0,
  status        position_status NOT NULL DEFAULT 'open',
  opened_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  closed_at     TIMESTAMPTZ
);
CREATE INDEX ON positions (account_id, status);

-- ───────────────────────── accounting / risk / audit ─────────────────────────
-- Double-entry ledger: every cash movement is two balanced rows.
CREATE TABLE ledger_entries (
  id          BIGSERIAL PRIMARY KEY,
  account_id  UUID NOT NULL REFERENCES accounts(id),
  ts          TIMESTAMPTZ NOT NULL DEFAULT now(),
  entry_type  TEXT NOT NULL,                   -- 'fill','fee','funding','pnl_realized'
  ref_id      UUID,                            -- order/fill/position
  delta_cash  NUMERIC(38,18) NOT NULL,
  balance_after NUMERIC(38,18) NOT NULL
);

CREATE TABLE equity_snapshots (              -- hypertable; powers the equity curve
  account_id  UUID NOT NULL REFERENCES accounts(id),
  ts          TIMESTAMPTZ NOT NULL,
  equity      NUMERIC(38,18) NOT NULL,
  cash        NUMERIC(38,18) NOT NULL,
  unrealized  NUMERIC(38,18) NOT NULL,
  drawdown_pct NUMERIC(8,4) NOT NULL,
  PRIMARY KEY (account_id, ts)
);
SELECT create_hypertable('equity_snapshots','ts', chunk_time_interval => INTERVAL '30 days');

CREATE TABLE risk_events (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id  UUID NOT NULL REFERENCES accounts(id),
  ts          TIMESTAMPTZ NOT NULL DEFAULT now(),
  kind        TEXT NOT NULL,                   -- 'daily_dd_hit','weekly_dd_hit','kill_switch','preservation_on'
  severity    TEXT NOT NULL,                   -- 'info','warn','critical'
  detail      JSONB NOT NULL DEFAULT '{}'
);

-- ───────────────────────── news / sentiment / on-chain ─────────────────────────
CREATE TABLE news_items (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source      TEXT NOT NULL,
  headline    TEXT NOT NULL,
  url         TEXT,
  published_at TIMESTAMPTZ NOT NULL,
  sentiment   NUMERIC(5,4),                    -- -1..1
  impact      NUMERIC(5,4),                    -- 0..1 model-estimated impact
  raw         JSONB
);
CREATE TABLE news_instrument (
  news_id       UUID REFERENCES news_items(id),
  instrument_id BIGINT REFERENCES instruments(id),
  PRIMARY KEY (news_id, instrument_id)
);

CREATE TABLE onchain_metrics (               -- hypertable
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  ts          TIMESTAMPTZ NOT NULL,
  metric      TEXT NOT NULL,                   -- 'active_addr','exchange_netflow','whale_tx'
  value       NUMERIC(38,18) NOT NULL,
  PRIMARY KEY (instrument_id, metric, ts)
);
```

---

## Redis key design

| Key / structure | Type | Purpose | TTL |
|-----------------|------|---------|-----|
| `md.{symbol}.{tf}` | Stream | closed bars | maxlen ~10k |
| `ai.score.req/res` | Stream | scoring pipeline | consumer-group |
| `exec.order.new`, `exec.fill` | Stream | execution pipeline | consumer-group |
| `feat:{symbol}` | Hash | latest features (indicators, vol) | 5 m |
| `pos:{account_id}` | Hash | live position snapshot for dashboard | live |
| `equity:{account_id}` | String | latest equity (for fast risk checks) | live |
| `lock:risk_leader` | String (SET NX PX) | risk_manager leader election | 5 s |
| `ratelimit:{broker}` | Sorted set | broker API rate limiting | rolling |
| `daily_pnl:{account_id}:{date}` | String | running daily PnL for DD check | EOD |

---

## Data retention & integrity

- **Audit immutability:** `signals`, `orders`, `fills`, `ledger_entries`, `risk_events`
  are append-mostly; updates restricted to `orders.status`/`updated_at`. Enforced via
  row-level triggers + a separate read-only audit role.
- **Reconciliation job** (every N min) compares broker-reported positions/balances against
  the local ledger and raises a `risk_event` on drift → can trigger preservation mode.
- **Timescale compression** on OHLCV/metrics chunks > 7 days; downsample raw 1m to 1h after 90d.
- **Backups:** RDS automated daily snapshots + PITR; logical dumps of config tables to S3.
