"""Configuration for the live trader."""
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the same directory as this file
_env_path = Path(__file__).parent / ".env"
load_dotenv(_env_path)


@dataclass
class TradingConfig:
    # Alpaca
    alpaca_api_key: str = os.getenv("ALPACA_API_KEY", "")
    alpaca_secret_key: str = os.getenv("ALPACA_SECRET_KEY", "")
    trading_mode: str = os.getenv("TRADING_MODE", "paper")  # "paper" or "live"

    # Risk
    risk_per_trade: float = float(os.getenv("RISK_PER_TRADE", "0.02"))
    max_daily_loss: float = float(os.getenv("MAX_DAILY_LOSS", "0.05"))
    max_positions: int = int(os.getenv("MAX_POSITIONS", "3"))
    confidence_threshold: int = int(os.getenv("CONFIDENCE_THRESHOLD", "65"))

    # Trading
    symbols: list[str] = None  # type: ignore
    timeframe: str = os.getenv("TIMEFRAME", "1Min")
    check_interval: int = int(os.getenv("CHECK_INTERVAL", "60"))

    def __post_init__(self):
        symbols_str = os.getenv("SYMBOLS", "BTC/USD,ETH/USD")
        self.symbols = [s.strip() for s in symbols_str.split(",")]

    @property
    def is_live(self) -> bool:
        return self.trading_mode.lower() == "live"

    @property
    def base_url(self) -> str:
        if self.is_live:
            return "https://api.alpaca.markets"
        return "https://paper-api.alpaca.markets"

    @property
    def data_url(self) -> str:
        return "https://data.alpaca.markets"

    # Account
    starting_balance: float = float(os.getenv("STARTING_BALANCE", "100000"))

    def validate(self) -> list[str]:
        errors = []
        if not self.alpaca_api_key:
            errors.append("ALPACA_API_KEY is required")
        if not self.alpaca_secret_key:
            errors.append("ALPACA_SECRET_KEY is required")
        if self.risk_per_trade > 0.05:
            errors.append("RISK_PER_TRADE > 5% is dangerously high")
        if self.max_daily_loss > 0.10:
            errors.append("MAX_DAILY_LOSS > 10% is dangerously high")
        return errors


config = TradingConfig()
