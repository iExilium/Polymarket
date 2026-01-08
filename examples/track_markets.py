#!/usr/bin/env python3
"""
Example script to fetch and display current Polymarket markets.
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.polymarket_api import PolymarketAPI
from src.fee_calculator import calculate_effective_odds


async def main():
    api = PolymarketAPI()
    
    print("=" * 70)
    print("📊 POLYMARKET ACTIVE MARKETS")
    print("=" * 70)
    print()
    
    try:
        markets = await api.get_markets(limit=20)
        
        if not markets:
            print("No markets found. The API may be rate limited.")
            print("Try again in a few minutes.")
            return
        
        print(f"Found {len(markets)} markets\n")
        
        for i, market in enumerate(markets, 1):
            print(f"{i}. {market.question[:70]}...")
            print(f"   YES: {market.yes_price:.1%} | NO: {market.no_price:.1%}")
            print(f"   Volume: ${market.volume:,.0f} | 24h: ${market.volume_24h:,.0f}")
            
            # Show fee-adjusted odds for YES bet
            if market.yes_price > 0:
                odds = calculate_effective_odds(market.yes_price)
                print(f"   Fee-adj ROI if YES wins: {odds['roi_if_win_percent']:.1f}%")
            
            print()
        
        # Detailed analysis of top market by volume
        top_market = max(markets, key=lambda m: m.volume_24h)
        
        print("=" * 70)
        print("🔥 TOP MARKET BY 24H VOLUME")
        print("=" * 70)
        print()
        print(f"Question: {top_market.question}")
        print(f"24h Volume: ${top_market.volume_24h:,.0f}")
        print(f"Total Volume: ${top_market.volume:,.0f}")
        print(f"Liquidity: ${top_market.liquidity:,.0f}")
        print()
        
        print("Fee-Adjusted Analysis:")
        print("-" * 40)
        
        # YES bet analysis
        yes_odds = calculate_effective_odds(top_market.yes_price)
        print(f"\nBuying YES at {top_market.yes_price:.1%}:")
        print(f"  Implied probability: {yes_odds['implied_probability']:.1f}%")
        print(f"  ROI if YES wins: {yes_odds['roi_if_win_percent']:.1f}%")
        print(f"  Break-even probability: {yes_odds['break_even_probability']:.1f}%")
        print(f"  Edge needed to be +EV: {yes_odds['edge_needed']:.2f}%")
        
        # NO bet analysis  
        no_odds = calculate_effective_odds(top_market.no_price)
        print(f"\nBuying NO at {top_market.no_price:.1%}:")
        print(f"  Implied probability: {no_odds['implied_probability']:.1f}%")
        print(f"  ROI if NO wins: {no_odds['roi_if_win_percent']:.1f}%")
        print(f"  Break-even probability: {no_odds['break_even_probability']:.1f}%")
        print(f"  Edge needed to be +EV: {no_odds['edge_needed']:.2f}%")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await api.close()


if __name__ == "__main__":
    asyncio.run(main())
