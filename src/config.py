"""
Configuration management for the Polymarket Fee Bot.
"""
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class TwitterConfig:
    """Twitter API configuration."""
    api_key: str
    api_secret: str
    access_token: str
    access_secret: str
    bearer_token: str
    enabled: bool = False

    @classmethod
    def from_env(cls) -> "TwitterConfig":
        return cls(
            api_key=os.getenv("TWITTER_API_KEY", ""),
            api_secret=os.getenv("TWITTER_API_SECRET", ""),
            access_token=os.getenv("TWITTER_ACCESS_TOKEN", ""),
            access_secret=os.getenv("TWITTER_ACCESS_SECRET", ""),
            bearer_token=os.getenv("TWITTER_BEARER_TOKEN", ""),
            enabled=os.getenv("ENABLE_TWITTER_POSTING", "false").lower() == "true",
        )

    def is_configured(self) -> bool:
        return all([
            self.api_key,
            self.api_secret,
            self.access_token,
            self.access_secret,
        ])


@dataclass
class BotConfig:
    """Main bot configuration."""
    min_trade_size_usd: float
    polling_interval_seconds: int
    tracked_wallets: list[str]
    twitter: TwitterConfig

    @classmethod
    def from_env(cls) -> "BotConfig":
        wallets_str = os.getenv("TRACKED_WALLETS", "")
        tracked_wallets = [w.strip() for w in wallets_str.split(",") if w.strip()]

        return cls(
            min_trade_size_usd=float(os.getenv("MIN_TRADE_SIZE_USD", "1000")),
            polling_interval_seconds=int(os.getenv("POLLING_INTERVAL_SECONDS", "60")),
            tracked_wallets=tracked_wallets,
            twitter=TwitterConfig.from_env(),
        )


# Polymarket Constants
POLYMARKET_FEE_RATE = 0.02  # 2% fee on net winnings
POLYMARKET_CLOB_API = "https://clob.polymarket.com"
POLYMARKET_GAMMA_API = "https://gamma-api.polymarket.com"

# Create global config instance
config = BotConfig.from_env()
