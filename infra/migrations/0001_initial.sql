-- Initial schema (see docs/02-database-design.md). Apply via Alembic or psql.
-- Requires: CREATE EXTENSION IF NOT EXISTS timescaledb; pgcrypto; citext;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- ─── enums ───
CREATE TYPE asset_class     AS ENUM ('crypto','forex','stock','etf');
CREATE TYPE trade_mode      AS ENUM ('paper','live');
CREATE TYPE order_side      AS ENUM ('buy','sell');
CREATE TYPE order_type      AS ENUM ('market','limit','stop','stop_limit');
CREATE TYPE order_status    AS ENUM ('pending','submitted','partial','filled','cancelled','rejected','expired');
CREATE TYPE position_status AS ENUM ('open','closed');
CREATE TYPE strategy_family AS ENUM ('trend','scalp','momentum','breakout','mean_reversion','volatility');
CREATE TYPE strategy_state  AS ENUM ('research','backtest','walk_forward','paper','live','disabled');
CREATE TYPE market_regime   AS ENUM ('trending_up','trending_down','ranging','high_vol','low_vol','crisis');

-- ─── identity / accounts ───
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         CITEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'owner',
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE accounts (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id           UUID NOT NULL REFERENCES users(id),
  mode              trade_mode NOT NULL DEFAULT 'paper',
  base_currency     TEXT NOT NULL DEFAULT 'USD',
  starting_equity   NUMERIC(38,18) NOT NULL,
  cash              NUMERIC(38,18) NOT NULL,
  equity            NUMERIC(38,18) NOT NULL,
  capital_tier      SMALLINT NOT NULL DEFAULT 0,
  preservation_mode BOOLEAN NOT NULL DEFAULT false,
  is_halted         BOOLEAN NOT NULL DEFAULT false,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, mode)
);

CREATE TABLE broker_connections (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id),
  broker        TEXT NOT NULL,
  secret_ref    TEXT NOT NULL,
  asset_classes asset_class[] NOT NULL,
  is_active     BOOLEAN NOT NULL DEFAULT true,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ─── instruments / market data ───
CREATE TABLE instruments (
  id            BIGSERIAL PRIMARY KEY,
  symbol        TEXT NOT NULL,
  asset_class   asset_class NOT NULL,
  venue         TEXT NOT NULL,
  tick_size     NUMERIC(38,18) NOT NULL,
  lot_size      NUMERIC(38,18) NOT NULL,
  min_notional  NUMERIC(38,18) NOT NULL,
  fee_bps_taker NUMERIC(10,4) NOT NULL,
  fee_bps_maker NUMERIC(10,4) NOT NULL,
  is_fractional BOOLEAN NOT NULL DEFAULT true,
  is_active     BOOLEAN NOT NULL DEFAULT true,
  UNIQUE (symbol, venue)
);

CREATE TABLE ohlcv_bars (
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  tf            TEXT NOT NULL,
  ts            TIMESTAMPTZ NOT NULL,
  open  NUMERIC(38,18) NOT NULL,
  high  NUMERIC(38,18) NOT NULL,
  low   NUMERIC(38,18) NOT NULL,
  close NUMERIC(38,18) NOT NULL,
  volume NUMERIC(38,18) NOT NULL,
  PRIMARY KEY (instrument_id, tf, ts)
);
SELECT create_hypertable('ohlcv_bars', 'ts', chunk_time_interval => INTERVAL '7 days');

-- ─── strategies / models ───
CREATE TABLE strategies (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name        TEXT UNIQUE NOT NULL,
  family      strategy_family NOT NULL,
  state       strategy_state NOT NULL DEFAULT 'research',
  params      JSONB NOT NULL DEFAULT '{}',
  regimes     market_regime[] NOT NULL DEFAULT '{}',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE model_versions (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name         TEXT NOT NULL,
  version      TEXT NOT NULL,
  artifact_uri TEXT NOT NULL,
  metrics      JSONB NOT NULL DEFAULT '{}',
  is_active    BOOLEAN NOT NULL DEFAULT false,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (name, version)
);

-- ─── signals → orders → fills → positions ───
CREATE TABLE signals (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id       UUID NOT NULL REFERENCES accounts(id),
  instrument_id    BIGINT NOT NULL REFERENCES instruments(id),
  strategy_id      UUID NOT NULL REFERENCES strategies(id),
  model_version_id UUID REFERENCES model_versions(id),
  side             order_side NOT NULL,
  regime           market_regime NOT NULL,
  confidence       NUMERIC(5,2) NOT NULL,
  prob_win         NUMERIC(6,5),
  expected_r       NUMERIC(10,4),
  feature_snapshot JSONB NOT NULL,
  entry_ref        NUMERIC(38,18),
  stop_ref         NUMERIC(38,18),
  tp_ref           NUMERIC(38,18),
  decision         TEXT NOT NULL,
  reject_reason    TEXT,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_signals_account_ts ON signals (account_id, created_at DESC);

CREATE TABLE orders (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id      UUID NOT NULL REFERENCES accounts(id),
  signal_id       UUID REFERENCES signals(id),
  instrument_id   BIGINT NOT NULL REFERENCES instruments(id),
  broker_order_id TEXT,
  side            order_side NOT NULL,
  type            order_type NOT NULL,
  qty             NUMERIC(38,18) NOT NULL,
  limit_price     NUMERIC(38,18),
  stop_price      NUMERIC(38,18),
  status          order_status NOT NULL DEFAULT 'pending',
  mode            trade_mode NOT NULL,
  idempotency_key TEXT UNIQUE NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_orders_account_status ON orders (account_id, status);

CREATE TABLE fills (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id       UUID NOT NULL REFERENCES orders(id),
  qty            NUMERIC(38,18) NOT NULL,
  price          NUMERIC(38,18) NOT NULL,
  fee            NUMERIC(38,18) NOT NULL,
  filled_at      TIMESTAMPTZ NOT NULL,
  broker_fill_id TEXT
);

CREATE TABLE positions (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id    UUID NOT NULL REFERENCES accounts(id),
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  side          order_side NOT NULL,
  qty           NUMERIC(38,18) NOT NULL,
  avg_entry     NUMERIC(38,18) NOT NULL,
  stop_price    NUMERIC(38,18),
  tp_price      NUMERIC(38,18),
  realized_pnl  NUMERIC(38,18) NOT NULL DEFAULT 0,
  status        position_status NOT NULL DEFAULT 'open',
  opened_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  closed_at     TIMESTAMPTZ
);
CREATE INDEX ix_positions_account_status ON positions (account_id, status);

-- ─── accounting / risk / audit ───
CREATE TABLE ledger_entries (
  id            BIGSERIAL PRIMARY KEY,
  account_id    UUID NOT NULL REFERENCES accounts(id),
  ts            TIMESTAMPTZ NOT NULL DEFAULT now(),
  entry_type    TEXT NOT NULL,
  ref_id        UUID,
  delta_cash    NUMERIC(38,18) NOT NULL,
  balance_after NUMERIC(38,18) NOT NULL
);

CREATE TABLE equity_snapshots (
  account_id   UUID NOT NULL REFERENCES accounts(id),
  ts           TIMESTAMPTZ NOT NULL,
  equity       NUMERIC(38,18) NOT NULL,
  cash         NUMERIC(38,18) NOT NULL,
  unrealized   NUMERIC(38,18) NOT NULL,
  drawdown_pct NUMERIC(8,4) NOT NULL,
  PRIMARY KEY (account_id, ts)
);
SELECT create_hypertable('equity_snapshots', 'ts', chunk_time_interval => INTERVAL '30 days');

CREATE TABLE risk_events (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  account_id UUID NOT NULL REFERENCES accounts(id),
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  kind       TEXT NOT NULL,
  severity   TEXT NOT NULL,
  detail     JSONB NOT NULL DEFAULT '{}'
);

-- ─── news / sentiment / on-chain ───
CREATE TABLE news_items (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source       TEXT NOT NULL,
  headline     TEXT NOT NULL,
  url          TEXT,
  published_at TIMESTAMPTZ NOT NULL,
  sentiment    NUMERIC(5,4),
  impact       NUMERIC(5,4),
  raw          JSONB
);
CREATE TABLE news_instrument (
  news_id       UUID REFERENCES news_items(id),
  instrument_id BIGINT REFERENCES instruments(id),
  PRIMARY KEY (news_id, instrument_id)
);

CREATE TABLE onchain_metrics (
  instrument_id BIGINT NOT NULL REFERENCES instruments(id),
  ts            TIMESTAMPTZ NOT NULL,
  metric        TEXT NOT NULL,
  value         NUMERIC(38,18) NOT NULL,
  PRIMARY KEY (instrument_id, metric, ts)
);
SELECT create_hypertable('onchain_metrics', 'ts', chunk_time_interval => INTERVAL '30 days');
