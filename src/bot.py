"""
Main Polymarket Fee Bot - tracks trades and posts updates with fee-adjusted P&L.
"""
import asyncio
import signal
import sys
from datetime import datetime, timezone
from typing import Optional

from .config import config, BotConfig
from .polymarket_api import PolymarketAPI
from .fee_calculator import FeeCalculator, calculate_effective_odds
from .trade_tracker import TradeTracker, WhaleTacker, TradeAlert
from .twitter_poster import (
    TwitterPoster, 
    RateLimitedPoster, 
    MockTwitterPoster
)


class PolymarketFeeBot:
    """Main bot that tracks Polymarket trades and posts fee-adjusted updates."""
    
    def __init__(
        self,
        bot_config: Optional[BotConfig] = None,
        dry_run: bool = True,
    ):
        """
        Initialize the bot.
        
        Args:
            bot_config: Configuration for the bot
            dry_run: If True, don't actually post to Twitter
        """
        self.config = bot_config or config
        self.dry_run = dry_run
        
        # Initialize components
        self.api = PolymarketAPI()
        self.fee_calculator = FeeCalculator()
        
        # Initialize tracker
        if self.config.tracked_wallets:
            self.tracker = WhaleTacker(
                api=self.api,
                whale_threshold_usd=self.config.min_trade_size_usd,
                tracked_wallets=self.config.tracked_wallets,
                fee_calculator=self.fee_calculator,
            )
        else:
            self.tracker = TradeTracker(
                api=self.api,
                min_trade_size_usd=self.config.min_trade_size_usd,
                fee_calculator=self.fee_calculator,
            )
        
        # Initialize Twitter poster
        if dry_run:
            self.poster = MockTwitterPoster()
        elif self.config.twitter.enabled and self.config.twitter.is_configured():
            self.poster = RateLimitedPoster(self.config.twitter)
        else:
            self.poster = MockTwitterPoster()
        
        # Register callback
        self.tracker.add_callback(self._on_new_alert)
        
        self._running = False
        self._stats = {
            "started_at": None,
            "alerts_generated": 0,
            "tweets_posted": 0,
        }
    
    def _on_new_alert(self, alert: TradeAlert):
        """Handle new trade alerts."""
        self._stats["alerts_generated"] += 1
        
        print(f"\n🔔 New Alert: {alert.alert_type}")
        print("-" * 50)
        print(alert.message)
        print("-" * 50)
        
        # Post to Twitter
        if self.poster:
            result = self.poster.post_trade_alert(alert)
            if result:
                self._stats["tweets_posted"] += 1
    
    async def run(self):
        """Run the bot."""
        self._running = True
        self._stats["started_at"] = datetime.now(timezone.utc).isoformat()
        
        print("=" * 60)
        print("🤖 POLYMARKET FEE BOT")
        print("=" * 60)
        print(f"Min trade size: ${self.config.min_trade_size_usd:,.0f}")
        print(f"Polling interval: {self.config.polling_interval_seconds}s")
        print(f"Twitter posting: {'ENABLED' if not self.dry_run and self.config.twitter.enabled else 'DRY RUN'}")
        print(f"Tracked wallets: {len(self.config.tracked_wallets)}")
        print("=" * 60)
        print()
        
        # Verify Twitter if enabled
        if not self.dry_run and self.config.twitter.is_configured():
            print("Verifying Twitter credentials...")
            if self.poster.verify_credentials():
                print("✅ Twitter authenticated")
            else:
                print("❌ Twitter authentication failed - running in dry run mode")
                self.poster = MockTwitterPoster()
        
        print("Starting trade monitoring...")
        print("Press Ctrl+C to stop\n")
        
        try:
            await self.tracker.start_tracking(
                interval_seconds=self.config.polling_interval_seconds
            )
        except asyncio.CancelledError:
            pass
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Gracefully shutdown the bot."""
        print("\nShutting down...")
        self._running = False
        self.tracker.stop_tracking()
        await self.api.close()
        print("Bot stopped.")
        self._print_stats()
    
    def _print_stats(self):
        """Print bot statistics."""
        tracker_stats = self.tracker.get_stats()
        poster_stats = self.poster.get_stats() if hasattr(self.poster, 'get_stats') else {}
        
        print("\n" + "=" * 40)
        print("📊 SESSION STATS")
        print("=" * 40)
        print(f"Started: {self._stats['started_at']}")
        print(f"Trades seen: {tracker_stats['total_trades_seen']}")
        print(f"Alerts generated: {self._stats['alerts_generated']}")
        print(f"Tweets posted: {self._stats['tweets_posted']}")
        print("=" * 40)


async def run_bot(dry_run: bool = True):
    """Run the bot with proper signal handling."""
    bot = PolymarketFeeBot(dry_run=dry_run)
    
    # Set up signal handlers
    loop = asyncio.get_event_loop()
    
    def signal_handler():
        print("\nReceived shutdown signal...")
        asyncio.create_task(bot.shutdown())
    
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            # Windows doesn't support add_signal_handler
            pass
    
    await bot.run()


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Polymarket Fee Bot")
    parser.add_argument(
        "--live", 
        action="store_true",
        help="Enable live Twitter posting (default: dry run)"
    )
    parser.add_argument(
        "--min-trade",
        type=float,
        default=None,
        help="Minimum trade size in USD to track"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Polling interval in seconds"
    )
    
    args = parser.parse_args()
    
    # Update config if args provided
    if args.min_trade:
        config.min_trade_size_usd = args.min_trade
    if args.interval:
        config.polling_interval_seconds = args.interval
    
    dry_run = not args.live
    
    asyncio.run(run_bot(dry_run=dry_run))


if __name__ == "__main__":
    main()
