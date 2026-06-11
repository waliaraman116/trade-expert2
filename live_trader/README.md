# TradeXpert Live Trader

Real-money autonomous trading bot connected to Alpaca.

## ⚠️ Risk Warning

This bot trades with **real money** when `TRADING_MODE=live`. You can lose your entire account balance. Start with paper trading to validate performance.

## Setup

### 1. Get Alpaca API Keys

- **Paper trading** (free, no real money): https://app.alpaca.markets → Paper Trading → API Keys
- **Live trading** (real money): https://alpaca.markets → sign up, fund account → API Keys

### 2. Install Dependencies

```bash
cd live_trader
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 4. Run

```bash
# Paper mode (default, safe)
python main.py

# Check account status
python main.py --status

# Emergency close all positions
python main.py --close-all
```

## To Switch to Live Trading

Edit `.env`:
```
TRADING_MODE=live
```

Make sure your Alpaca account is funded and uses **live API keys** (not paper keys).

## How It Works

1. **Data Collection**: Fetches real OHLCV bars from Alpaca for each symbol
2. **Indicators**: Computes 30+ technical indicators (EMAs, RSI, MACD, ADX, Bollinger, Volume, etc.)
3. **Regime Detection**: Classifies market as Trending Up/Down, Ranging, or High Volatility
4. **Signal Generation**: Multi-factor scoring produces BUY/SELL signals with 0-100 confidence
5. **Risk Gating**: Every signal passes through 7 risk gates before execution:
   - Kill switch check
   - Confidence threshold (default: 65%)
   - Max positions limit
   - Daily loss limit
   - Consecutive loss protection
   - Minimum equity check
   - Position sizing (risk-capped to % of equity per trade)
6. **Execution**: Places market orders via Alpaca API
7. **Monitoring**: Checks existing positions for stop-loss management

## Risk Management

| Parameter | Default | Description |
|-----------|---------|-------------|
| `RISK_PER_TRADE` | 2% | Max risk per single trade |
| `MAX_DAILY_LOSS` | 5% | Daily loss limit before halt |
| `MAX_POSITIONS` | 3 | Max concurrent positions |
| `CONFIDENCE_THRESHOLD` | 65 | Min confidence to trade |
| Consecutive losses | 3 | Enters preservation mode |
| Emergency stop | -5% | Force-closes losing position |

## Supported Assets

- **Crypto**: BTC/USD, ETH/USD, SOL/USD, etc. (24/7 trading)
- **Stocks**: Any Alpaca-supported ticker (market hours only)

## Trade Log

All trades are logged to `trade_log.json` with full audit trail.
