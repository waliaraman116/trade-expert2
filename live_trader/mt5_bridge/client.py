"""MT5 Bridge Client — connects to the EA running on MetaTrader 5.

This client communicates with the MT5 EA via TCP socket. The EA runs on
your Windows machine (or VPS) where MT5 is installed. The Python trader
on macOS sends commands and receives market data through this bridge.

Protocol: JSON messages over TCP, newline-delimited.
"""
from __future__ import annotations

import json
import logging
import socket
import time
from dataclasses import dataclass
from typing import Optional, List, Dict, Any

log = logging.getLogger("mt5_bridge")


@dataclass
class MT5Account:
    login: int
    balance: float
    equity: float
    margin: float
    free_margin: float
    leverage: int
    currency: str
    server: str
    profit: float


@dataclass
class MT5Position:
    ticket: int
    symbol: str
    type: str  # "buy" or "sell"
    volume: float
    open_price: float
    current_price: float
    sl: float
    tp: float
    profit: float
    swap: float
    comment: str


@dataclass
class MT5Bar:
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class MT5OrderResult:
    success: bool
    ticket: int
    message: str
    price: float
    volume: float


class MT5Client:
    """TCP client that talks to the MT5 Expert Advisor bridge."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5555, timeout: float = 10.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock: Optional[socket.socket] = None

    def connect(self) -> bool:
        """Connect to the MT5 EA bridge."""
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.settimeout(self.timeout)
            self._sock.connect((self.host, self.port))
            log.info(f"Connected to MT5 bridge at {self.host}:{self.port}")
            return True
        except Exception as e:
            log.error(f"Failed to connect to MT5 bridge: {e}")
            self._sock = None
            return False

    def disconnect(self):
        """Close the connection."""
        if self._sock:
            try:
                self._sock.close()
            except:
                pass
            self._sock = None

    def _send_command(self, command: dict) -> Optional[dict]:
        """Send a JSON command and receive response."""
        if not self._sock:
            if not self.connect():
                return None

        try:
            msg = json.dumps(command) + "\n"
            self._sock.sendall(msg.encode("utf-8"))

            # Receive response
            buffer = b""
            while b"\n" not in buffer:
                chunk = self._sock.recv(4096)
                if not chunk:
                    raise ConnectionError("Connection closed")
                buffer += chunk

            response = json.loads(buffer.decode("utf-8").strip())
            return response

        except (ConnectionError, socket.timeout, json.JSONDecodeError) as e:
            log.error(f"MT5 bridge communication error: {e}")
            self.disconnect()
            return None

    def get_account(self) -> Optional[MT5Account]:
        """Get account info from MT5."""
        resp = self._send_command({"action": "get_account"})
        if not resp or resp.get("error"):
            return None
        return MT5Account(
            login=resp.get("login", 0),
            balance=resp.get("balance", 0),
            equity=resp.get("equity", 0),
            margin=resp.get("margin", 0),
            free_margin=resp.get("free_margin", 0),
            leverage=resp.get("leverage", 0),
            currency=resp.get("currency", "USD"),
            server=resp.get("server", ""),
            profit=resp.get("profit", 0),
        )

    def get_positions(self) -> List[MT5Position]:
        """Get all open positions."""
        resp = self._send_command({"action": "get_positions"})
        if not resp or resp.get("error"):
            return []
        positions = resp.get("positions", [])
        return [
            MT5Position(
                ticket=p.get("ticket", 0),
                symbol=p.get("symbol", ""),
                type="buy" if p.get("type", 0) == 0 else "sell",
                volume=p.get("volume", 0),
                open_price=p.get("open_price", 0),
                current_price=p.get("current_price", 0),
                sl=p.get("sl", 0),
                tp=p.get("tp", 0),
                profit=p.get("profit", 0),
                swap=p.get("swap", 0),
                comment=p.get("comment", ""),
            )
            for p in positions
        ]

    def get_bars(self, symbol: str, timeframe: str = "M1", count: int = 100) -> List[MT5Bar]:
        """Get historical bars from MT5."""
        resp = self._send_command({
            "action": "get_bars",
            "symbol": symbol,
            "timeframe": timeframe,
            "count": count,
        })
        if not resp or resp.get("error"):
            return []
        bars = resp.get("bars", [])
        return [
            MT5Bar(
                time=b.get("time", 0),
                open=b.get("open", 0),
                high=b.get("high", 0),
                low=b.get("low", 0),
                close=b.get("close", 0),
                volume=b.get("volume", 0),
            )
            for b in bars
        ]

    def get_tick(self, symbol: str) -> Optional[Dict[str, float]]:
        """Get latest tick (bid/ask) for a symbol."""
        resp = self._send_command({
            "action": "get_tick",
            "symbol": symbol,
        })
        if not resp or resp.get("error"):
            return None
        return {
            "bid": resp.get("bid", 0),
            "ask": resp.get("ask", 0),
            "last": resp.get("last", 0),
            "spread": resp.get("spread", 0),
            "time": resp.get("time", 0),
        }

    def place_order(
        self,
        symbol: str,
        side: str,
        volume: float,
        sl: float = 0,
        tp: float = 0,
        comment: str = "TradeXpert",
    ) -> Optional[MT5OrderResult]:
        """Place a market order on MT5."""
        resp = self._send_command({
            "action": "place_order",
            "symbol": symbol,
            "type": 0 if side == "buy" else 1,  # 0=BUY, 1=SELL
            "volume": volume,
            "sl": sl,
            "tp": tp,
            "comment": comment,
        })
        if not resp:
            return None
        return MT5OrderResult(
            success=resp.get("success", False),
            ticket=resp.get("ticket", 0),
            message=resp.get("message", ""),
            price=resp.get("price", 0),
            volume=resp.get("volume", volume),
        )

    def close_position(self, ticket: int) -> bool:
        """Close a specific position by ticket."""
        resp = self._send_command({
            "action": "close_position",
            "ticket": ticket,
        })
        return resp.get("success", False) if resp else False

    def close_all(self) -> bool:
        """Close all open positions."""
        resp = self._send_command({"action": "close_all"})
        return resp.get("success", False) if resp else False

    def modify_position(self, ticket: int, sl: float = 0, tp: float = 0) -> bool:
        """Modify stop loss / take profit of an existing position."""
        resp = self._send_command({
            "action": "modify_position",
            "ticket": ticket,
            "sl": sl,
            "tp": tp,
        })
        return resp.get("success", False) if resp else False

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get symbol specification (pip value, lot size, etc.)."""
        resp = self._send_command({
            "action": "get_symbol_info",
            "symbol": symbol,
        })
        if not resp or resp.get("error"):
            return None
        return resp

    def is_connected(self) -> bool:
        """Check if bridge is connected and responding."""
        resp = self._send_command({"action": "ping"})
        return resp is not None and resp.get("status") == "ok"
