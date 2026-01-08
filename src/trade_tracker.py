"""
Trade tracker for monitoring Polymarket activity and generating alerts.
"""
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional, Callable
from collections import defaultdict
import json

from .polymarket_api import PolymarketAPI, Trade, Market
from .fee_calculator import FeeCalculator, calculate_effective_odds


@dataclass
class TradeAlert:
    """An alert for a significant trade."""
    trade: Trade
    market: Optional[Market]
    alert_type: str  # "large_trade", "whale_activity", "significant_move"
    message: str
    fee_adjusted_details: dict
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def to_dict(self) -> dict:
        return {
            "trade": self.trade.to_dict(),
            "alert_type": self.alert_type,
            "message": self.message,
            "fee_adjusted_details": self.fee_adjusted_details,
            "timestamp": self.timestamp.isoformat(),
        }


class TradeTracker:
    """Tracks trades and generates alerts for significant activity."""
    
    def __init__(
        self,
        api: PolymarketAPI,
        min_trade_size_usd: float = 1000,
        fee_calculator: Optional[FeeCalculator] = None,
    ):
        self.api = api
        self.min_trade_size = min_trade_size_usd
        self.fee_calc = fee_calculator or FeeCalculator()
        self.seen_trades: set[str] = set()
        self.trade_history: list[Trade] = []
        self.alerts: list[TradeAlert] = []
        self.callbacks: list[Callable[[TradeAlert], None]] = []
        self._running = False
    
    def add_callback(self, callback: Callable[[TradeAlert], None]):
        """Add a callback to be called when new alerts are generated."""
        self.callbacks.append(callback)
    
    def _notify_callbacks(self, alert: TradeAlert):
        """Notify all callbacks of a new alert."""
        for callback in self.callbacks:
            try:
                callback(alert)
            except Exception as e:
                print(f"Callback error: {e}")
    
    async def check_for_new_trades(self) -> list[TradeAlert]:
        """Check for new trades and generate alerts."""
        new_alerts = []
        
        try:
            trades = await self.api.get_large_trades(
                min_size_usd=self.min_trade_size,
                limit=100
            )
            
            for trade in trades:
                if trade.id in self.seen_trades:
                    continue
                
                self.seen_trades.add(trade.id)
                self.trade_history.append(trade)
                
                # Generate alert
                alert = await self._create_alert(trade)
                if alert:
                    new_alerts.append(alert)
                    self.alerts.append(alert)
                    self._notify_callbacks(alert)
            
            # Keep history manageable
            if len(self.seen_trades) > 10000:
                oldest = list(self.seen_trades)[:5000]
                for trade_id in oldest:
                    self.seen_trades.discard(trade_id)
            
            if len(self.trade_history) > 1000:
                self.trade_history = self.trade_history[-500:]
                
        except Exception as e:
            print(f"Error checking trades: {e}")
        
        return new_alerts
    
    async def _create_alert(self, trade: Trade) -> Optional[TradeAlert]:
        """Create an alert for a trade."""
        # Get market info if we can
        market = None
        if trade.market_id:
            market = await self.api.get_market(trade.market_id)
        
        # Calculate fee-adjusted details
        fee_details = self._calculate_fee_details(trade, market)
        
        # Generate message
        message = self._format_trade_message(trade, market, fee_details)
        
        return TradeAlert(
            trade=trade,
            market=market,
            alert_type="large_trade",
            message=message,
            fee_adjusted_details=fee_details,
        )
    
    def _calculate_fee_details(self, trade: Trade, market: Optional[Market]) -> dict:
        """Calculate fee-adjusted P&L details for a trade."""
        # Calculate potential outcomes
        if trade.is_buy:
            # Bought shares - calculate potential P&L
            win_result = self.fee_calc.calculate_potential_payout(
                entry_price=trade.price,
                shares=trade.size,
                win=True,
            )
            lose_result = self.fee_calc.calculate_potential_payout(
                entry_price=trade.price,
                shares=trade.size,
                win=False,
            )
            
            odds_analysis = calculate_effective_odds(trade.price)
            
            return {
                "trade_cost": round(trade.amount_usd, 2),
                "potential_if_wins": {
                    "gross_payout": win_result.gross_payout,
                    "fee": win_result.fee_amount,
                    "net_payout": win_result.net_payout,
                    "net_profit": win_result.net_profit,
                    "roi_percent": win_result.roi_percent,
                },
                "potential_if_loses": {
                    "payout": lose_result.net_payout,
                    "loss": abs(lose_result.net_profit),
                },
                "effective_odds": odds_analysis,
                "max_profit": win_result.net_profit,
                "max_loss": trade.amount_usd,
                "risk_reward_ratio": round(
                    win_result.net_profit / trade.amount_usd, 2
                ) if trade.amount_usd > 0 else 0,
            }
        else:
            # Sold shares - immediate P&L depends on original entry (unknown)
            return {
                "trade_proceeds": round(trade.amount_usd, 2),
                "shares_sold": trade.size,
                "sale_price": trade.price,
                "note": "P&L depends on original entry price",
            }
    
    def _format_trade_message(
        self,
        trade: Trade,
        market: Optional[Market],
        fee_details: dict,
    ) -> str:
        """Format a trade into a message for posting."""
        lines = []
        
        # Header with trade direction
        direction = "🟢 BUY" if trade.is_buy else "🔴 SELL"
        amount_str = f"${trade.amount_usd:,.0f}"
        
        lines.append(f"{direction} {amount_str}")
        
        # Market info
        question = trade.market_question or (market.question if market else "Unknown Market")
        if len(question) > 100:
            question = question[:97] + "..."
        lines.append(f"📊 {question}")
        
        # Position details
        outcome_emoji = "✅" if trade.outcome.lower() == "yes" else "❌"
        lines.append(
            f"{outcome_emoji} {trade.outcome} @ {trade.price:.1%} "
            f"({trade.size:,.0f} shares)"
        )
        
        # Fee-adjusted P&L for buys
        if trade.is_buy and "potential_if_wins" in fee_details:
            win_info = fee_details["potential_if_wins"]
            lines.append("")
            lines.append("💰 If wins (after 2% fee):")
            lines.append(
                f"   Net profit: ${win_info['net_profit']:,.2f} "
                f"({win_info['roi_percent']:+.1f}%)"
            )
            lines.append(f"   Fee paid: ${win_info['fee']:,.2f}")
            
            lines.append(f"❌ If loses: -${fee_details['max_loss']:,.2f}")
        
        # Current market probability
        if market:
            lines.append("")
            lines.append(f"📈 Current: Yes {market.yes_price:.1%} | No {market.no_price:.1%}")
            lines.append(f"📊 24h Vol: ${market.volume_24h:,.0f}")
        
        # Timestamp
        lines.append("")
        lines.append(f"🕐 {trade.timestamp.strftime('%H:%M UTC')}")
        
        return "\n".join(lines)
    
    def format_short_message(self, alert: TradeAlert) -> str:
        """Format a shorter message suitable for Twitter."""
        trade = alert.trade
        fee_details = alert.fee_adjusted_details
        
        direction = "🟢" if trade.is_buy else "🔴"
        amount = f"${trade.amount_usd:,.0f}"
        
        question = trade.market_question or "Unknown"
        if len(question) > 60:
            question = question[:57] + "..."
        
        msg = f"{direction} {amount} {trade.outcome} @ {trade.price:.0%}\n"
        msg += f"📊 {question}\n"
        
        if trade.is_buy and "potential_if_wins" in fee_details:
            win = fee_details["potential_if_wins"]
            msg += f"💰 Win: +${win['net_profit']:,.0f} ({win['roi_percent']:+.0f}%) after fees\n"
            msg += f"❌ Lose: -${fee_details['max_loss']:,.0f}"
        
        return msg
    
    async def start_tracking(self, interval_seconds: int = 60):
        """Start continuous tracking of trades."""
        self._running = True
        print(f"Starting trade tracker (checking every {interval_seconds}s)...")
        
        while self._running:
            alerts = await self.check_for_new_trades()
            if alerts:
                print(f"Generated {len(alerts)} new alerts")
            
            await asyncio.sleep(interval_seconds)
    
    def stop_tracking(self):
        """Stop the trade tracker."""
        self._running = False
    
    def get_recent_alerts(self, count: int = 10) -> list[TradeAlert]:
        """Get the most recent alerts."""
        return self.alerts[-count:]
    
    def get_stats(self) -> dict:
        """Get tracking statistics."""
        return {
            "total_trades_seen": len(self.seen_trades),
            "total_alerts": len(self.alerts),
            "history_size": len(self.trade_history),
            "is_running": self._running,
        }


class WhaleTacker(TradeTracker):
    """Extended tracker focused on whale activity."""
    
    def __init__(
        self,
        api: PolymarketAPI,
        whale_threshold_usd: float = 10000,
        tracked_wallets: Optional[list[str]] = None,
        **kwargs
    ):
        super().__init__(api, min_trade_size_usd=whale_threshold_usd, **kwargs)
        self.tracked_wallets = set(tracked_wallets or [])
        self.wallet_activity: dict[str, list[Trade]] = defaultdict(list)
    
    async def _create_alert(self, trade: Trade) -> Optional[TradeAlert]:
        """Create alert with whale-specific info."""
        # Track wallet activity
        if trade.trader_address:
            self.wallet_activity[trade.trader_address].append(trade)
        
        # Check if this is a tracked wallet
        is_tracked = trade.trader_address in self.tracked_wallets
        
        alert = await super()._create_alert(trade)
        
        if alert and is_tracked:
            alert.alert_type = "tracked_wallet"
            alert.message = f"🐋 TRACKED WALLET\n{alert.message}"
        
        return alert
    
    def get_wallet_summary(self, wallet: str) -> dict:
        """Get summary of a wallet's activity."""
        trades = self.wallet_activity.get(wallet, [])
        
        if not trades:
            return {"wallet": wallet, "trades": 0, "volume": 0}
        
        total_volume = sum(t.amount_usd for t in trades)
        buys = [t for t in trades if t.is_buy]
        sells = [t for t in trades if not t.is_buy]
        
        return {
            "wallet": wallet,
            "total_trades": len(trades),
            "total_volume": round(total_volume, 2),
            "buy_count": len(buys),
            "sell_count": len(sells),
            "buy_volume": round(sum(t.amount_usd for t in buys), 2),
            "sell_volume": round(sum(t.amount_usd for t in sells), 2),
            "first_seen": min(t.timestamp for t in trades).isoformat(),
            "last_seen": max(t.timestamp for t in trades).isoformat(),
        }
    
    def get_top_wallets(self, limit: int = 10) -> list[dict]:
        """Get the most active wallets by volume."""
        wallet_volumes = []
        
        for wallet, trades in self.wallet_activity.items():
            volume = sum(t.amount_usd for t in trades)
            wallet_volumes.append((wallet, volume, len(trades)))
        
        wallet_volumes.sort(key=lambda x: x[1], reverse=True)
        
        return [
            {
                "wallet": w[:8] + "..." + w[-6:] if len(w) > 20 else w,
                "full_address": w,
                "volume": round(v, 2),
                "trades": c,
            }
            for w, v, c in wallet_volumes[:limit]
        ]
