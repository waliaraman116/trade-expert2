# 07 · Broker & Exchange Integrations

Every venue sits behind one **BrokerAdapter** interface. The OMS and risk manager are 100%
venue-agnostic; adding a broker means writing one adapter, not touching the engine.

```python
class BrokerAdapter(Protocol):
    name: str
    asset_classes: set[AssetClass]
    supports_fractional: bool
    supports_native_oco: bool          # can the venue hold SL+TP natively?

    async def get_account(self) -> AccountInfo: ...      # cash, buying power
    async def get_positions(self) -> list[BrokerPosition]: ...
    async def get_instrument(self, symbol: str) -> InstrumentSpec: ...  # tick, lot, min_notional, fees
    async def place_order(self, req: OrderRequest) -> OrderAck: ...      # idempotent
    async def cancel_order(self, broker_order_id: str) -> None: ...
    async def stream_fills(self) -> AsyncIterator[FillEvent]: ...
    async def stream_market_data(self, symbols: list[str]) -> AsyncIterator[MarketEvent]: ...
    def health(self) -> HealthStatus: ...
```

A **capability matrix** lets the execution layer adapt: if `supports_native_oco` is false,
the OMS synthesizes the stop/target locally and manages it.

---

## Supported venues (phased)

| Venue | Asset classes | Why | Min order | Fractional / micro |
|-------|---------------|-----|-----------|--------------------|
| **Alpaca** | US stocks, ETFs (+ crypto) | Best fractional-share API, paper trading built in, low/zero commission | ~$1 notional | ✅ fractional shares |
| **Binance** *(or region-appropriate alt)* | Crypto | Deep liquidity, tiny min-notional (~$5–10), maker/taker fees | ~$5–10 | ✅ fractional coin |
| **Coinbase Advanced** | Crypto | Regulated US option, good for small balances | ~$1–2 | ✅ |
| **OANDA** | Forex (+ CFDs where legal) | True micro-lot / units-based sizing, transparent spreads | 1 unit | ✅ micro-lot (units) |

> **$10 reality:** start on **crypto venues + Alpaca paper**. Forex (OANDA) and stocks
> come online at higher capital tiers (see [`08-risk-management.md`](08-risk-management.md)).
> Always begin in each venue's **paper/sandbox** environment.

---

## Execution / OMS behavior

- **Order lifecycle** state machine: `pending → submitted → (partial) → filled | cancelled | rejected | expired`. Each transition persisted (`orders`, `fills`) and published (`exec.fill`).
- **Idempotency:** every order carries a client `idempotency_key` (also `orders.idempotency_key UNIQUE`). Retries/reconnects never double-send.
- **SL/TP attachment:** native OCO when supported; otherwise OMS places entry, then manages
  stop/target locally (monitors price, sends exit on trigger). Trailing stops always managed
  by the OMS using live price.
- **Partial fills:** position avg-entry updated per fill; risk re-evaluated on the realized size.
- **Reconciliation loop:** periodically pulls broker positions/balance, diffs against local
  ledger; drift raises a `risk_event` and can trigger preservation mode / kill switch.
- **Rate limiting & backoff:** per-broker Redis sliding-window limiter; exponential backoff
  with jitter on 429/5xx; circuit breaker marks adapter unhealthy → risk manager blocks new
  entries on that venue.

## Security of credentials

- Keys stored in **AWS Secrets Manager** (or Vault); DB holds only `secret_ref`.
- Adapters fetch keys at runtime via least-privilege IAM; keys never logged, never sent to
  the browser, never in env files in prod. Rotation supported without redeploy.
- Per-key scope: request **trade-only** permissions, **never withdrawal** scope.

## Adding a new broker (checklist)

1. Implement `BrokerAdapter`; map venue symbols ↔ canonical `instruments`.
2. Fill the capability matrix (fractional, OCO, min_notional, fees) — feeds the cost gate.
3. Provide sandbox credentials; pass the adapter conformance test suite (orders, cancels,
   fills, reconnect, partial fills, rate-limit handling).
4. Run in paper mode end-to-end before any live enablement.
