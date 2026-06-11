# MetaTrader 5 Bridge Setup

## How It Works

```
┌─────────────────┐         TCP/5555         ┌────────────────────┐
│  Your Mac       │◄───────────────────────►  │  MT5 (Windows/VPS) │
│  Python Trader  │      JSON protocol        │  TradeXpert EA     │
└─────────────────┘                           └────────────────────┘
```

The EA runs as a TCP server inside MT5. Your Python trader connects and sends trade commands.

## Step 1: Install the EA on MetaTrader 5

1. Open MT5 on your Windows machine (or VPS)
2. Go to **File → Open Data Folder**
3. Navigate to `MQL5/Experts/`
4. Copy `TradeXpert_EA.mq5` into that folder
5. In MT5, go to **Navigator → Expert Advisors**
6. Right-click → **Refresh**
7. Drag **TradeXpert_EA** onto any chart (e.g., EURUSD M1)

## Step 2: Configure the EA

When you attach it to the chart:
- **ServerPort**: 5555 (default)
- **MaxConnections**: 1

## Step 3: Enable AutoTrading

- Click the **AutoTrading** button in MT5 toolbar (it should be green)
- In EA settings, make sure **Allow Algo Trading** is checked
- Allow **DLL imports** if prompted

## Step 4: Allow Network Access

In MT5: **Tools → Options → Expert Advisors**
- Check "Allow WebRequest for listed URL" (not needed for local)
- If connecting from another machine, make sure port 5555 is open in firewall

## Step 5: Run the Python Trader

```bash
# If MT5 is on the SAME machine:
python mt5_trader.py

# If MT5 is on a Windows VPS (e.g., IP 192.168.1.50):
python mt5_trader.py --host 192.168.1.50

# Check connection:
python mt5_trader.py --status

# Emergency close all:
python mt5_trader.py --close-all
```

## Supported Symbols

The trader scans these by default (adjust in mt5_trader.py):
- **Forex**: EURUSD, GBPUSD, USDJPY
- **Metals**: XAUUSD (Gold)
- **Crypto**: BTCUSD, ETHUSD
- **Indices**: US30, NAS100, GER40

Symbol names may vary by broker (e.g., "XAUUSD" vs "Gold" vs "GOLD.").
Check your broker's symbol list and update the `MT5_SYMBOLS` dict in `mt5_trader.py`.

## Settings

| Parameter | Value | Description |
|-----------|-------|-------------|
| Confidence | 95% | Only trades with near-certainty |
| Max Drawdown | 1% | Halts trading if equity drops 1% from peak |
| Risk/Trade | 0.5% | $500 risk on $100K account |
| Max Positions | 8 | Concurrent trades |
| Cycle Speed | 5 sec | Scans all symbols every 5 seconds |

## Troubleshooting

- **"Cannot connect to MT5 bridge"** → Make sure EA is attached and AutoTrading is enabled
- **"Failed to get account"** → EA may not have trading permissions
- **Orders rejected** → Check MT5 Journal tab for the error message
- **Wrong symbol names** → Compare with Market Watch in MT5, update MT5_SYMBOLS dict
