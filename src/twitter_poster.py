"""
Twitter/X posting functionality for the Polymarket bot.
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional
import tweepy

from .config import TwitterConfig
from .trade_tracker import TradeAlert


class TwitterPoster:
    """Posts updates to Twitter/X."""
    
    def __init__(self, config: TwitterConfig):
        self.config = config
        self._client: Optional[tweepy.Client] = None
        self._api: Optional[tweepy.API] = None
        self.enabled = config.enabled and config.is_configured()
        self._tweet_count = 0
        self._last_tweet_time: Optional[datetime] = None
    
    def _get_client(self) -> tweepy.Client:
        """Get or create the Twitter client."""
        if self._client is None:
            self._client = tweepy.Client(
                bearer_token=self.config.bearer_token,
                consumer_key=self.config.api_key,
                consumer_secret=self.config.api_secret,
                access_token=self.config.access_token,
                access_token_secret=self.config.access_secret,
            )
        return self._client
    
    def _get_api(self) -> tweepy.API:
        """Get or create the Twitter API (v1.1)."""
        if self._api is None:
            auth = tweepy.OAuth1UserHandler(
                self.config.api_key,
                self.config.api_secret,
                self.config.access_token,
                self.config.access_secret,
            )
            self._api = tweepy.API(auth)
        return self._api
    
    def post_tweet(self, text: str) -> Optional[str]:
        """
        Post a tweet.
        
        Args:
            text: The tweet text (max 280 characters)
            
        Returns:
            Tweet ID if successful, None otherwise
        """
        if not self.enabled:
            print(f"[DRY RUN] Would tweet:\n{text}\n")
            return None
        
        try:
            # Truncate if needed
            if len(text) > 280:
                text = text[:277] + "..."
            
            client = self._get_client()
            response = client.create_tweet(text=text)
            
            if response.data:
                tweet_id = response.data["id"]
                self._tweet_count += 1
                self._last_tweet_time = datetime.now(timezone.utc)
                print(f"Posted tweet: {tweet_id}")
                return tweet_id
            
        except tweepy.TweepyException as e:
            print(f"Twitter error: {e}")
        except Exception as e:
            print(f"Error posting tweet: {e}")
        
        return None
    
    def post_thread(self, tweets: list[str]) -> list[str]:
        """
        Post a thread of tweets.
        
        Args:
            tweets: List of tweet texts
            
        Returns:
            List of tweet IDs
        """
        if not self.enabled:
            print(f"[DRY RUN] Would post thread with {len(tweets)} tweets:")
            for i, t in enumerate(tweets, 1):
                print(f"  {i}. {t[:50]}...")
            return []
        
        tweet_ids = []
        reply_to = None
        
        try:
            client = self._get_client()
            
            for text in tweets:
                if len(text) > 280:
                    text = text[:277] + "..."
                
                if reply_to:
                    response = client.create_tweet(
                        text=text,
                        in_reply_to_tweet_id=reply_to
                    )
                else:
                    response = client.create_tweet(text=text)
                
                if response.data:
                    tweet_id = response.data["id"]
                    tweet_ids.append(tweet_id)
                    reply_to = tweet_id
                    self._tweet_count += 1
            
            self._last_tweet_time = datetime.now(timezone.utc)
            
        except tweepy.TweepyException as e:
            print(f"Twitter error: {e}")
        except Exception as e:
            print(f"Error posting thread: {e}")
        
        return tweet_ids
    
    def post_trade_alert(self, alert: TradeAlert) -> Optional[str]:
        """Post a trade alert to Twitter."""
        # Use the short message format for Twitter
        from .trade_tracker import TradeTracker
        
        # Create a basic short message
        trade = alert.trade
        fee_details = alert.fee_adjusted_details
        
        direction = "🟢" if trade.is_buy else "🔴"
        amount = f"${trade.amount_usd:,.0f}"
        
        question = trade.market_question or "Unknown Market"
        if len(question) > 80:
            question = question[:77] + "..."
        
        lines = [
            f"{direction} {amount} {trade.outcome} @ {trade.price:.0%}",
            f"📊 {question}",
        ]
        
        if trade.is_buy and "potential_if_wins" in fee_details:
            win = fee_details["potential_if_wins"]
            lines.append(f"💰 If wins: +${win['net_profit']:,.0f} ({win['roi_percent']:+.0f}%) after fees")
            lines.append(f"❌ If loses: -${fee_details['max_loss']:,.0f}")
        
        lines.append("")
        lines.append("#Polymarket #PredictionMarkets")
        
        text = "\n".join(lines)
        return self.post_tweet(text)
    
    def get_stats(self) -> dict:
        """Get posting statistics."""
        return {
            "enabled": self.enabled,
            "configured": self.config.is_configured(),
            "tweets_posted": self._tweet_count,
            "last_tweet": self._last_tweet_time.isoformat() if self._last_tweet_time else None,
        }
    
    def verify_credentials(self) -> bool:
        """Verify Twitter credentials are valid."""
        if not self.config.is_configured():
            print("Twitter credentials not configured")
            return False
        
        try:
            client = self._get_client()
            me = client.get_me()
            if me.data:
                print(f"Authenticated as @{me.data.username}")
                return True
        except Exception as e:
            print(f"Credential verification failed: {e}")
        
        return False


class RateLimitedPoster(TwitterPoster):
    """Twitter poster with rate limiting."""
    
    def __init__(
        self,
        config: TwitterConfig,
        min_interval_seconds: int = 60,
        max_tweets_per_hour: int = 30,
    ):
        super().__init__(config)
        self.min_interval = min_interval_seconds
        self.max_per_hour = max_tweets_per_hour
        self._recent_tweets: list[datetime] = []
    
    def _can_tweet(self) -> bool:
        """Check if we can tweet based on rate limits."""
        now = datetime.now(timezone.utc)
        
        # Check minimum interval
        if self._last_tweet_time:
            elapsed = (now - self._last_tweet_time).total_seconds()
            if elapsed < self.min_interval:
                return False
        
        # Check hourly limit
        hour_ago = now.replace(second=0, microsecond=0)
        from datetime import timedelta
        hour_ago = now - timedelta(hours=1)
        
        self._recent_tweets = [t for t in self._recent_tweets if t > hour_ago]
        
        if len(self._recent_tweets) >= self.max_per_hour:
            return False
        
        return True
    
    def post_tweet(self, text: str) -> Optional[str]:
        """Post a tweet with rate limiting."""
        if not self._can_tweet():
            print("Rate limited - skipping tweet")
            return None
        
        result = super().post_tweet(text)
        
        if result:
            self._recent_tweets.append(datetime.now(timezone.utc))
        
        return result
    
    def post_trade_alert(self, alert: TradeAlert) -> Optional[str]:
        """Post alert with rate limiting."""
        if not self._can_tweet():
            print("Rate limited - skipping alert")
            return None
        
        result = super().post_trade_alert(alert)
        
        if result:
            self._recent_tweets.append(datetime.now(timezone.utc))
        
        return result


class MockTwitterPoster(TwitterPoster):
    """Mock poster for testing (logs instead of posting)."""
    
    def __init__(self):
        # Create a dummy config
        config = TwitterConfig(
            api_key="",
            api_secret="",
            access_token="",
            access_secret="",
            bearer_token="",
            enabled=False,
        )
        super().__init__(config)
        self.posted_tweets: list[str] = []
    
    def post_tweet(self, text: str) -> Optional[str]:
        """Mock tweet - just log it."""
        self.posted_tweets.append(text)
        print(f"\n{'='*50}")
        print("📱 MOCK TWEET:")
        print(f"{'='*50}")
        print(text)
        print(f"{'='*50}")
        print(f"Characters: {len(text)}/280")
        print()
        return f"mock_{len(self.posted_tweets)}"
    
    def post_trade_alert(self, alert: TradeAlert) -> Optional[str]:
        """Mock alert post."""
        # Generate the tweet text
        trade = alert.trade
        fee_details = alert.fee_adjusted_details
        
        direction = "🟢" if trade.is_buy else "🔴"
        amount = f"${trade.amount_usd:,.0f}"
        
        question = trade.market_question or "Unknown Market"
        if len(question) > 80:
            question = question[:77] + "..."
        
        lines = [
            f"{direction} {amount} {trade.outcome} @ {trade.price:.0%}",
            f"📊 {question}",
        ]
        
        if trade.is_buy and "potential_if_wins" in fee_details:
            win = fee_details["potential_if_wins"]
            lines.append(f"💰 If wins: +${win['net_profit']:,.0f} ({win['roi_percent']:+.0f}%) after fees")
            lines.append(f"❌ If loses: -${fee_details['max_loss']:,.0f}")
        
        lines.append("")
        lines.append("#Polymarket #PredictionMarkets")
        
        text = "\n".join(lines)
        return self.post_tweet(text)
