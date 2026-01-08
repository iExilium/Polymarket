"""
Polymarket API client for fetching market data, trades, and prices.
"""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
import aiohttp
import requests

from .config import POLYMARKET_CLOB_API, POLYMARKET_GAMMA_API


@dataclass
class Market:
    """Represents a Polymarket prediction market."""
    id: str
    condition_id: str
    question: str
    description: str
    end_date: Optional[datetime]
    outcomes: list[str]
    outcome_prices: list[float]
    volume: float
    volume_24h: float
    liquidity: float
    active: bool
    closed: bool
    
    @property
    def yes_price(self) -> float:
        """Get the YES outcome price (probability)."""
        if self.outcome_prices:
            return self.outcome_prices[0]
        return 0.0
    
    @property
    def no_price(self) -> float:
        """Get the NO outcome price."""
        if len(self.outcome_prices) > 1:
            return self.outcome_prices[1]
        return 1.0 - self.yes_price


@dataclass
class Trade:
    """Represents a trade on Polymarket."""
    id: str
    market_id: str
    market_question: str
    trader_address: str
    side: str  # "BUY" or "SELL"
    outcome: str  # "Yes" or "No"
    price: float
    size: float  # Number of shares
    amount_usd: float  # Total USD value
    timestamp: datetime
    transaction_hash: Optional[str] = None
    
    @property
    def is_buy(self) -> bool:
        return self.side.upper() == "BUY"
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "market_id": self.market_id,
            "market_question": self.market_question,
            "trader_address": self.trader_address,
            "side": self.side,
            "outcome": self.outcome,
            "price": self.price,
            "size": self.size,
            "amount_usd": self.amount_usd,
            "timestamp": self.timestamp.isoformat(),
        }


class PolymarketAPI:
    """Client for interacting with Polymarket APIs."""
    
    def __init__(self):
        self.clob_base = POLYMARKET_CLOB_API
        self.gamma_base = POLYMARKET_GAMMA_API
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def get_markets(self, limit: int = 100, active: bool = True) -> list[Market]:
        """Fetch active markets from Polymarket."""
        session = await self._get_session()
        
        params = {
            "limit": limit,
            "active": str(active).lower(),
            "closed": "false",
            "order": "volume24hr",
            "ascending": "false",
        }
        
        try:
            async with session.get(f"{self.gamma_base}/markets", params=params) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                
                markets = []
                for item in data:
                    try:
                        # Skip closed markets
                        if item.get("closed", False):
                            continue
                            
                        # Parse outcomes (can be JSON string or comma-separated)
                        outcomes_raw = item.get("outcomes", "[\"Yes\", \"No\"]")
                        if isinstance(outcomes_raw, str):
                            if outcomes_raw.startswith("["):
                                import json
                                outcomes = json.loads(outcomes_raw)
                            else:
                                outcomes = outcomes_raw.split(",")
                        else:
                            outcomes = outcomes_raw or ["Yes", "No"]
                        
                        # Parse outcome prices (can be JSON string or comma-separated)
                        prices_str = item.get("outcomePrices", "[\"0.5\", \"0.5\"]")
                        if isinstance(prices_str, str):
                            if prices_str.startswith("["):
                                import json
                                prices = [float(p) for p in json.loads(prices_str)]
                            else:
                                prices = [float(p) for p in prices_str.split(",")]
                        else:
                            prices = [0.5, 0.5]
                        
                        # Skip markets with no meaningful prices
                        if all(p == 0 for p in prices):
                            continue
                        
                        market = Market(
                            id=item.get("id", ""),
                            condition_id=item.get("conditionId", ""),
                            question=item.get("question", ""),
                            description=item.get("description", ""),
                            end_date=None,  # Parse if needed
                            outcomes=outcomes,
                            outcome_prices=prices,
                            volume=float(item.get("volume", 0) or 0),
                            volume_24h=float(item.get("volume24hr", 0) or 0),
                            liquidity=float(item.get("liquidity", 0) or 0),
                            active=item.get("active", True),
                            closed=item.get("closed", False),
                        )
                        markets.append(market)
                    except (KeyError, ValueError, TypeError) as e:
                        continue
                
                return markets
        except Exception as e:
            print(f"Error fetching markets: {e}")
            return []
    
    async def get_market(self, market_id: str) -> Optional[Market]:
        """Fetch a specific market by ID."""
        session = await self._get_session()
        
        try:
            async with session.get(f"{self.gamma_base}/markets/{market_id}") as resp:
                if resp.status != 200:
                    return None
                item = await resp.json()
                
                outcomes = item.get("outcomes", "Yes,No").split(",")
                prices_str = item.get("outcomePrices", "0.5,0.5")
                if isinstance(prices_str, str):
                    prices = [float(p) for p in prices_str.split(",")]
                else:
                    prices = [0.5, 0.5]
                
                return Market(
                    id=item.get("id", ""),
                    condition_id=item.get("conditionId", ""),
                    question=item.get("question", ""),
                    description=item.get("description", ""),
                    end_date=None,
                    outcomes=outcomes,
                    outcome_prices=prices,
                    volume=float(item.get("volume", 0) or 0),
                    volume_24h=float(item.get("volume24hr", 0) or 0),
                    liquidity=float(item.get("liquidity", 0) or 0),
                    active=item.get("active", True),
                    closed=item.get("closed", False),
                )
        except Exception as e:
            print(f"Error fetching market {market_id}: {e}")
            return None
    
    async def get_recent_trades(self, limit: int = 100) -> list[Trade]:
        """Fetch recent trades across all markets."""
        session = await self._get_session()
        
        try:
            # Get trades from the CLOB API
            async with session.get(
                f"{self.clob_base}/trades",
                params={"limit": limit}
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                
                trades = []
                for item in data:
                    try:
                        trade = self._parse_trade(item)
                        if trade:
                            trades.append(trade)
                    except Exception:
                        continue
                
                return trades
        except Exception as e:
            print(f"Error fetching trades: {e}")
            return []
    
    async def get_market_trades(self, market_id: str, limit: int = 100) -> list[Trade]:
        """Fetch trades for a specific market."""
        session = await self._get_session()
        
        try:
            async with session.get(
                f"{self.clob_base}/trades",
                params={"market": market_id, "limit": limit}
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                
                trades = []
                for item in data:
                    try:
                        trade = self._parse_trade(item)
                        if trade:
                            trades.append(trade)
                    except Exception:
                        continue
                
                return trades
        except Exception as e:
            print(f"Error fetching market trades: {e}")
            return []
    
    async def get_large_trades(
        self, 
        min_size_usd: float = 1000,
        limit: int = 100
    ) -> list[Trade]:
        """Fetch large trades above a minimum USD threshold."""
        trades = await self.get_recent_trades(limit=limit * 2)
        return [t for t in trades if t.amount_usd >= min_size_usd][:limit]
    
    def _parse_trade(self, item: dict) -> Optional[Trade]:
        """Parse a trade from API response."""
        try:
            # Handle different API response formats
            price = float(item.get("price", 0))
            size = float(item.get("size", item.get("amount", 0)))
            amount_usd = price * size
            
            # Parse timestamp
            ts = item.get("timestamp", item.get("createdAt"))
            if isinstance(ts, (int, float)):
                timestamp = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            elif isinstance(ts, str):
                timestamp = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            else:
                timestamp = datetime.now(timezone.utc)
            
            return Trade(
                id=str(item.get("id", "")),
                market_id=item.get("market", item.get("marketId", "")),
                market_question=item.get("question", item.get("marketQuestion", "")),
                trader_address=item.get("maker", item.get("trader", "")),
                side=item.get("side", "BUY"),
                outcome=item.get("outcome", "Yes"),
                price=price,
                size=size,
                amount_usd=amount_usd,
                timestamp=timestamp,
                transaction_hash=item.get("transactionHash"),
            )
        except Exception:
            return None
    
    async def get_order_book(self, token_id: str) -> dict:
        """Fetch the order book for a specific token."""
        session = await self._get_session()
        
        try:
            async with session.get(
                f"{self.clob_base}/book",
                params={"token_id": token_id}
            ) as resp:
                if resp.status != 200:
                    return {"bids": [], "asks": []}
                return await resp.json()
        except Exception as e:
            print(f"Error fetching order book: {e}")
            return {"bids": [], "asks": []}
    
    async def get_price(self, token_id: str) -> Optional[float]:
        """Get the current price for a token."""
        session = await self._get_session()
        
        try:
            async with session.get(
                f"{self.clob_base}/price",
                params={"token_id": token_id}
            ) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                return float(data.get("price", 0))
        except Exception:
            return None


# Synchronous wrapper for simple use cases
class PolymarketAPISync:
    """Synchronous wrapper for the Polymarket API."""
    
    def __init__(self):
        self.gamma_base = POLYMARKET_GAMMA_API
        self.clob_base = POLYMARKET_CLOB_API
    
    def get_markets(self, limit: int = 100) -> list[dict]:
        """Fetch markets synchronously."""
        try:
            resp = requests.get(
                f"{self.gamma_base}/markets",
                params={"limit": limit, "active": "true", "closed": "false"}
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            print(f"Error: {e}")
        return []
    
    def get_market(self, market_id: str) -> Optional[dict]:
        """Fetch a specific market."""
        try:
            resp = requests.get(f"{self.gamma_base}/markets/{market_id}")
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            print(f"Error: {e}")
        return None
