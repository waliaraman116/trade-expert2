# 03 · Data Sources & Ingestion

The platform is only as good as its data. Each source is wrapped in a **connector** with a
uniform interface so the rest of the system never knows which vendor it came from.

```python
class DataConnector(Protocol):
    async def stream(self) -> AsyncIterator[CanonicalEvent]: ...
    async def backfill(self, symbol: str, start: datetime, end: datetime) -> list[Bar]: ...
    def health(self) -> HealthStatus: ...
```

---

## 1. Real-time market data

| Asset class | Primary (live) | Fallback | Notes |
|-------------|----------------|----------|-------|
| Crypto | Binance / Coinbase WS | Kraken | Native WS order book + trades; cheapest for $10 |
| Forex | OANDA / FXCM streaming | Polygon.io FX | Micro-lot support; true spreads |
| Stocks/ETF | Alpaca market data | Polygon.io | IEX or SIP feed; fractional support |

- All feeds normalized to canonical `Tick`, `Quote`, `Bar`, `OrderBookDelta`.
- **Gap detection & backfill:** on reconnect, the connector backfills missed bars via REST
  before resuming the stream so the engine never sees holes.
- **Clock discipline:** all events stamped with both venue time and ingest time; skew
  monitored, alerts if > 500 ms.

## 2. News feeds

- Providers: a newswire aggregator (e.g., a NewsAPI-class service), exchange announcements,
  crypto-native feeds. Webhook + polling hybrid.
- Pipeline: dedupe (hash of headline+source) → entity extraction (map to instruments) →
  sentiment + impact scoring (see [`05-ai-models.md`](05-ai-models.md)) → publish
  `feat.news.{symbol}` + persist `news_items`.

## 3. Economic calendar

- Source: an econ-calendar API (NFP, CPI, FOMC, rate decisions, GDP).
- Used by the **risk manager as a blackout filter**: configurable "no new entries N minutes
  around high-impact events" to avoid event-spike whipsaws — especially important for forex.
- Stored as scheduled events; the engine subscribes and the risk gate checks proximity.

## 4. Sentiment analysis

- Social/aggregate sentiment (crypto: aggregated social + funding-rate sentiment; equities:
  news-derived). Scored to `[-1, 1]` with a confidence weight.
- Treated as **one feature among many**, never a standalone trigger (social sentiment is
  noisy and easily manipulated).

## 5. On-chain analytics (crypto)

- Metrics: exchange net-flows, active addresses, whale transactions, stablecoin supply,
  funding rates, open interest.
- Provider: an on-chain data API (e.g., Glassnode/Dune-class). Persisted to `onchain_metrics`.
- Feeds regime detection and the volatility/breakout strategies.

---

## Ingestion guarantees

- **At-least-once** into Redis Streams; consumers are idempotent (keyed by event id).
- **Vendor failure isolation:** a dead vendor degrades only its asset class; circuit breaker
  marks the connector unhealthy and the risk manager refuses *new* entries on instruments
  with stale data (`data_staleness > threshold`).
- **Cost control:** market-data API usage is rate-limited and cached; for a $10 account you
  run on free/low tiers, so the system is built to operate within tight quotas (poll cadence
  adapts to tier).
