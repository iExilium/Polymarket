#!/usr/bin/env python3
"""
Demo script showing how Polymarket fees affect your P&L.

This demonstrates the 2% fee on net winnings that Polymarket charges.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.fee_calculator import (
    FeeCalculator, 
    calculate_effective_odds,
    quick_win_pnl,
    quick_loss_pnl,
)


def main():
    calc = FeeCalculator()
    
    print("=" * 60)
    print("📊 POLYMARKET FEE CALCULATOR DEMO")
    print("=" * 60)
    print()
    print("Polymarket charges a 2% fee on NET WINNINGS only.")
    print("No fee is charged on losing positions.")
    print()
    
    # Example 1: Simple winning trade
    print("-" * 60)
    print("EXAMPLE 1: Winning Trade")
    print("-" * 60)
    print()
    
    entry_price = 0.40  # 40 cents per share
    shares = 1000
    cost = entry_price * shares
    
    print(f"You buy 1000 YES shares at $0.40 each")
    print(f"Total cost: ${cost:.2f}")
    print()
    
    result = calc.calculate_potential_payout(entry_price, shares, win=True)
    
    print("If the market resolves YES:")
    print(f"  Gross payout: ${result.gross_payout:.2f}")
    print(f"  Gross profit: ${result.gross_profit:.2f}")
    print(f"  Fee (2% of profit): ${result.fee_amount:.2f}")
    print(f"  Net profit: ${result.net_profit:.2f}")
    print(f"  ROI: {result.roi_percent:.1f}%")
    print()
    
    # Example 2: Losing trade
    print("-" * 60)
    print("EXAMPLE 2: Losing Trade")
    print("-" * 60)
    print()
    
    lose_result = calc.calculate_potential_payout(entry_price, shares, win=False)
    
    print(f"Same position: 1000 YES shares at $0.40")
    print()
    print("If the market resolves NO:")
    print(f"  Payout: ${lose_result.gross_payout:.2f}")
    print(f"  Loss: ${abs(lose_result.net_profit):.2f}")
    print(f"  Fee: ${lose_result.fee_amount:.2f} (no fee on losses!)")
    print()
    
    # Example 3: Different entry prices
    print("-" * 60)
    print("EXAMPLE 3: Entry Price Comparison ($1000 bet)")
    print("-" * 60)
    print()
    
    prices = [0.10, 0.25, 0.50, 0.75, 0.90]
    
    print(f"{'Entry':>8} {'Shares':>10} {'If Win':>15} {'Fee':>10} {'Net Profit':>12} {'ROI':>10}")
    print("-" * 65)
    
    for price in prices:
        shares = 1000 / price  # $1000 bet
        result = calc.calculate_potential_payout(price, shares, win=True)
        print(
            f"${price:.2f}    "
            f"{shares:>10,.0f} "
            f"${result.gross_payout:>14,.2f} "
            f"${result.fee_amount:>9,.2f} "
            f"${result.net_profit:>11,.2f} "
            f"{result.roi_percent:>9.1f}%"
        )
    
    print()
    
    # Example 4: Effective odds analysis
    print("-" * 60)
    print("EXAMPLE 4: Effective Odds (Accounting for Fees)")
    print("-" * 60)
    print()
    
    print("How fees affect your edge requirement:")
    print()
    print(f"{'Price':>8} {'Implied':>10} {'Break-even':>12} {'Edge Needed':>12}")
    print("-" * 45)
    
    for price in [0.20, 0.40, 0.50, 0.60, 0.80]:
        odds = calculate_effective_odds(price)
        print(
            f"${price:.2f}    "
            f"{odds['implied_probability']:>9.1f}% "
            f"{odds['break_even_probability']:>11.1f}% "
            f"{odds['edge_needed']:>11.1f}%"
        )
    
    print()
    print("The 'Edge Needed' shows how much better than the market")
    print("probability you need to be to break even after fees.")
    print()
    
    # Example 5: Large whale trade
    print("-" * 60)
    print("EXAMPLE 5: Whale Trade Analysis")
    print("-" * 60)
    print()
    
    whale_cost = 100000  # $100k bet
    whale_price = 0.65   # 65 cents
    whale_shares = whale_cost / whale_price
    
    print(f"🐋 Whale buys ${whale_cost:,} worth of YES at ${whale_price}")
    print(f"   Shares: {whale_shares:,.0f}")
    print()
    
    win = calc.calculate_potential_payout(whale_price, whale_shares, win=True)
    lose = calc.calculate_potential_payout(whale_price, whale_shares, win=False)
    
    print("Potential Outcomes:")
    print(f"  ✅ If wins:")
    print(f"     Gross payout: ${win.gross_payout:,.2f}")
    print(f"     Fee: ${win.fee_amount:,.2f}")
    print(f"     Net profit: ${win.net_profit:,.2f}")
    print(f"     ROI: {win.roi_percent:.1f}%")
    print()
    print(f"  ❌ If loses:")
    print(f"     Loss: ${abs(lose.net_profit):,.2f}")
    print(f"     Fee: ${lose.fee_amount:.2f}")
    print()
    print(f"  Risk/Reward: {win.net_profit/whale_cost:.2f}x")
    print()
    
    print("=" * 60)
    print("Key Takeaways:")
    print("=" * 60)
    print("1. The 2% fee only applies to PROFITS, not total payout")
    print("2. No fees on losing trades")
    print("3. Lower entry prices = higher potential ROI (but higher risk)")
    print("4. You need slightly better than market odds to be +EV")
    print()


if __name__ == "__main__":
    main()
