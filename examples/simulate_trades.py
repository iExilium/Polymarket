#!/usr/bin/env python3
"""
Simulate trade alerts to test the bot without live data.
"""
import asyncio
import sys
import os
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.polymarket_api import Trade, Market
from src.trade_tracker import TradeAlert, TradeTracker
from src.fee_calculator import FeeCalculator
from src.twitter_poster import MockTwitterPoster


def create_sample_trade(
    question: str,
    outcome: str,
    price: float,
    amount_usd: float,
    side: str = "BUY",
) -> Trade:
    """Create a sample trade for testing."""
    shares = amount_usd / price
    
    return Trade(
        id=f"test_{hash(question)}",
        market_id=f"market_{hash(question)}",
        market_question=question,
        trader_address="0x1234...5678",
        side=side,
        outcome=outcome,
        price=price,
        size=shares,
        amount_usd=amount_usd,
        timestamp=datetime.now(timezone.utc),
    )


def create_sample_market(question: str, yes_price: float) -> Market:
    """Create a sample market for testing."""
    return Market(
        id=f"market_{hash(question)}",
        condition_id=f"cond_{hash(question)}",
        question=question,
        description="Sample market for testing",
        end_date=None,
        outcomes=["Yes", "No"],
        outcome_prices=[yes_price, 1 - yes_price],
        volume=1000000,
        volume_24h=100000,
        liquidity=50000,
        active=True,
        closed=False,
    )


async def main():
    print("=" * 60)
    print("🧪 TRADE SIMULATION DEMO")
    print("=" * 60)
    print()
    print("Simulating how trade alerts would look with fee calculations")
    print()
    
    fee_calc = FeeCalculator()
    poster = MockTwitterPoster()
    
    # Sample trades to simulate
    sample_trades = [
        {
            "question": "Will Bitcoin reach $100,000 by December 2024?",
            "outcome": "Yes",
            "price": 0.35,
            "amount": 5000,
        },
        {
            "question": "Will Taylor Swift endorse a presidential candidate in 2024?",
            "outcome": "No",
            "price": 0.42,
            "amount": 10000,
        },
        {
            "question": "Will the Federal Reserve cut rates before June 2024?",
            "outcome": "Yes",
            "price": 0.78,
            "amount": 25000,
        },
        {
            "question": "Will there be a government shutdown in 2024?",
            "outcome": "Yes",
            "price": 0.22,
            "amount": 50000,
        },
        {
            "question": "Will GPT-5 be released in 2024?",
            "outcome": "No",
            "price": 0.55,
            "amount": 15000,
        },
    ]
    
    for i, trade_data in enumerate(sample_trades, 1):
        print(f"\n{'='*60}")
        print(f"SIMULATED TRADE #{i}")
        print(f"{'='*60}")
        
        trade = create_sample_trade(
            question=trade_data["question"],
            outcome=trade_data["outcome"],
            price=trade_data["price"],
            amount_usd=trade_data["amount"],
        )
        
        market = create_sample_market(
            question=trade_data["question"],
            yes_price=trade_data["price"] if trade_data["outcome"] == "Yes" else 1 - trade_data["price"],
        )
        
        # Calculate fee details
        win_result = fee_calc.calculate_potential_payout(
            entry_price=trade.price,
            shares=trade.size,
            win=True,
        )
        
        fee_details = {
            "trade_cost": round(trade.amount_usd, 2),
            "potential_if_wins": {
                "gross_payout": win_result.gross_payout,
                "fee": win_result.fee_amount,
                "net_payout": win_result.net_payout,
                "net_profit": win_result.net_profit,
                "roi_percent": win_result.roi_percent,
            },
            "max_profit": win_result.net_profit,
            "max_loss": trade.amount_usd,
        }
        
        # Create alert
        alert = TradeAlert(
            trade=trade,
            market=market,
            alert_type="large_trade",
            message="",  # Will be formatted
            fee_adjusted_details=fee_details,
        )
        
        # Post the alert (mock)
        poster.post_trade_alert(alert)
        
        # Show detailed breakdown
        print("\n📊 FEE ANALYSIS:")
        print(f"  Entry price: ${trade.price:.2f} ({trade.price:.0%})")
        print(f"  Shares: {trade.size:,.0f}")
        print(f"  Total cost: ${trade.amount_usd:,.2f}")
        print()
        print("  If position WINS:")
        print(f"    Gross payout: ${win_result.gross_payout:,.2f}")
        print(f"    Gross profit: ${win_result.gross_profit:,.2f}")
        print(f"    Fee (2%): ${win_result.fee_amount:,.2f}")
        print(f"    Net profit: ${win_result.net_profit:,.2f}")
        print(f"    ROI: {win_result.roi_percent:.1f}%")
        print()
        print("  If position LOSES:")
        print(f"    Loss: ${trade.amount_usd:,.2f}")
        print(f"    Fee: $0.00 (no fee on losses)")
        
        await asyncio.sleep(0.5)  # Small delay between trades
    
    print("\n" + "=" * 60)
    print("📱 SUMMARY")
    print("=" * 60)
    print(f"Total mock tweets generated: {len(poster.posted_tweets)}")
    print()
    print("All tweets that would be posted:")
    for i, tweet in enumerate(poster.posted_tweets, 1):
        print(f"\n--- Tweet {i} ({len(tweet)} chars) ---")
        print(tweet)


if __name__ == "__main__":
    asyncio.run(main())
