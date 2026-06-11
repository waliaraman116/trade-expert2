"""Broker adapter factory. Selects the adapter for a venue + mode.

In paper mode (or when LIVE is not acknowledged) ALWAYS returns the PaperBroker,
regardless of venue — a hard safety interlock against accidental live orders.
"""
from __future__ import annotations

from decimal import Decimal

from pyshared.config import Settings

from .alpaca import AlpacaBroker
from .base import BrokerAdapter
from .binance import BinanceBroker
from .paper import PaperBroker


def get_broker(venue: str, settings: Settings) -> BrokerAdapter:
    if not settings.live_enabled:
        return PaperBroker()  # safety interlock

    if venue == "alpaca":
        import os
        return AlpacaBroker(os.getenv("ALPACA_KEY", ""), os.getenv("ALPACA_SECRET", ""),
                            paper=os.getenv("ALPACA_PAPER", "true").lower() == "true")
    if venue == "binance":
        import os
        return BinanceBroker(os.getenv("BINANCE_KEY", ""), os.getenv("BINANCE_SECRET", ""),
                             testnet=settings.trading_mode != "live")
    return PaperBroker()
