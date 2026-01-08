"""
Polymarket fee calculator for accurate P&L calculations.

Polymarket Fee Structure (as of 2024):
- Trading Fee: 2% on NET PROFIT (not on the trade itself)
- The fee is only charged when you win (close a position in profit)
- No fees on losing positions
- Market makers may have reduced fees

Example:
- Buy 100 YES shares at $0.60 = $60 cost
- Market resolves YES (price = $1.00)
- Gross payout: $100
- Gross profit: $40
- Fee (2% of profit): $0.80
- Net profit: $39.20
"""
from dataclasses import dataclass
from typing import Optional
from enum import Enum

from .config import POLYMARKET_FEE_RATE


class Outcome(Enum):
    YES = "Yes"
    NO = "No"


@dataclass
class Position:
    """Represents a position in a market."""
    market_id: str
    market_question: str
    outcome: Outcome
    shares: float
    avg_entry_price: float
    total_cost: float
    
    @property
    def cost_basis(self) -> float:
        """Total cost basis for the position."""
        return self.total_cost
    
    @property
    def break_even_price(self) -> float:
        """Price needed to break even (considering no fees on losses)."""
        return self.avg_entry_price


@dataclass
class TradeResult:
    """Result of a trade with fee calculations."""
    gross_payout: float
    gross_profit: float
    fee_amount: float
    net_profit: float
    net_payout: float
    roi_percent: float
    fee_rate: float = POLYMARKET_FEE_RATE
    
    @property
    def is_profitable(self) -> bool:
        return self.net_profit > 0


class FeeCalculator:
    """Calculator for Polymarket fees and P&L."""
    
    def __init__(self, fee_rate: float = POLYMARKET_FEE_RATE):
        """
        Initialize the fee calculator.
        
        Args:
            fee_rate: The fee rate as a decimal (default 0.02 = 2%)
        """
        self.fee_rate = fee_rate
    
    def calculate_fee(self, gross_profit: float) -> float:
        """
        Calculate the fee on a winning trade.
        
        Args:
            gross_profit: The gross profit before fees
            
        Returns:
            The fee amount (0 if no profit)
        """
        if gross_profit <= 0:
            return 0.0
        return gross_profit * self.fee_rate
    
    def calculate_trade_result(
        self,
        entry_price: float,
        exit_price: float,
        shares: float,
    ) -> TradeResult:
        """
        Calculate the result of a completed trade.
        
        Args:
            entry_price: Price paid per share (0-1)
            exit_price: Price received per share (0-1 for sell, 1 for winning resolution)
            shares: Number of shares traded
            
        Returns:
            TradeResult with all P&L details
        """
        cost = entry_price * shares
        gross_payout = exit_price * shares
        gross_profit = gross_payout - cost
        
        fee = self.calculate_fee(gross_profit)
        net_profit = gross_profit - fee
        net_payout = gross_payout - fee
        
        roi_percent = (net_profit / cost * 100) if cost > 0 else 0.0
        
        return TradeResult(
            gross_payout=round(gross_payout, 4),
            gross_profit=round(gross_profit, 4),
            fee_amount=round(fee, 4),
            net_profit=round(net_profit, 4),
            net_payout=round(net_payout, 4),
            roi_percent=round(roi_percent, 2),
            fee_rate=self.fee_rate,
        )
    
    def calculate_resolution_payout(
        self,
        position: Position,
        resolved_outcome: Outcome,
    ) -> TradeResult:
        """
        Calculate payout when a market resolves.
        
        Args:
            position: The position held
            resolved_outcome: The outcome that won
            
        Returns:
            TradeResult with P&L details
        """
        # If position outcome matches resolution, shares are worth $1 each
        if position.outcome == resolved_outcome:
            exit_price = 1.0
        else:
            exit_price = 0.0
        
        return self.calculate_trade_result(
            entry_price=position.avg_entry_price,
            exit_price=exit_price,
            shares=position.shares,
        )
    
    def calculate_potential_payout(
        self,
        entry_price: float,
        shares: float,
        win: bool = True,
    ) -> TradeResult:
        """
        Calculate potential payout for a position.
        
        Args:
            entry_price: Price paid per share
            shares: Number of shares
            win: Whether the position wins (resolves to $1)
            
        Returns:
            TradeResult with potential P&L
        """
        exit_price = 1.0 if win else 0.0
        return self.calculate_trade_result(entry_price, exit_price, shares)
    
    def calculate_current_value(
        self,
        entry_price: float,
        current_price: float,
        shares: float,
    ) -> TradeResult:
        """
        Calculate current unrealized P&L if sold at current price.
        
        Args:
            entry_price: Price paid per share
            current_price: Current market price
            shares: Number of shares
            
        Returns:
            TradeResult with current P&L
        """
        return self.calculate_trade_result(entry_price, current_price, shares)
    
    def estimate_break_even_exit(
        self,
        entry_price: float,
        shares: float,
    ) -> float:
        """
        Calculate the exit price needed to break even after fees.
        
        For a winning trade, you need to account for the 2% fee on profits.
        
        Returns:
            Exit price needed to break even
        """
        cost = entry_price * shares
        
        # If exit_price * shares = payout
        # profit = payout - cost
        # fee = profit * fee_rate (only if profit > 0)
        # net = payout - fee
        # 
        # To break even: net = cost
        # payout - profit * fee_rate = cost
        # payout - (payout - cost) * fee_rate = cost
        # payout * (1 - fee_rate) + cost * fee_rate = cost
        # payout = cost * (1 - fee_rate) / (1 - fee_rate)
        # payout = cost
        # 
        # Actually, for break-even, profit = 0, so fee = 0
        # Therefore break-even exit price = entry price
        
        return entry_price
    
    def format_pnl_summary(self, result: TradeResult, cost: float) -> str:
        """Format a P&L summary as a string."""
        emoji = "🟢" if result.is_profitable else "🔴"
        fee_note = f" (fee: ${result.fee_amount:.2f})" if result.fee_amount > 0 else ""
        
        return (
            f"{emoji} Cost: ${cost:.2f} → "
            f"Net: ${result.net_payout:.2f} "
            f"({result.roi_percent:+.1f}%){fee_note}"
        )


class BulkFeeCalculator(FeeCalculator):
    """Calculator for bulk trade analysis with fees."""
    
    def calculate_portfolio_pnl(
        self,
        positions: list[Position],
        current_prices: dict[str, float],  # market_id -> current_price
    ) -> dict:
        """
        Calculate P&L for a portfolio of positions.
        
        Returns summary statistics for the entire portfolio.
        """
        total_cost = 0.0
        total_current_value = 0.0
        total_potential_win = 0.0
        total_potential_loss = 0.0
        total_fees_if_sold = 0.0
        total_fees_if_won = 0.0
        
        position_results = []
        
        for pos in positions:
            current_price = current_prices.get(pos.market_id, pos.avg_entry_price)
            
            # Current value if sold
            current_result = self.calculate_current_value(
                pos.avg_entry_price, current_price, pos.shares
            )
            
            # Potential if position wins
            win_result = self.calculate_potential_payout(
                pos.avg_entry_price, pos.shares, win=True
            )
            
            # Potential if position loses
            lose_result = self.calculate_potential_payout(
                pos.avg_entry_price, pos.shares, win=False
            )
            
            total_cost += pos.total_cost
            total_current_value += current_result.net_payout
            total_potential_win += win_result.net_payout
            total_potential_loss += lose_result.net_payout
            total_fees_if_sold += current_result.fee_amount
            total_fees_if_won += win_result.fee_amount
            
            position_results.append({
                "position": pos,
                "current_result": current_result,
                "win_result": win_result,
                "lose_result": lose_result,
            })
        
        return {
            "total_cost": round(total_cost, 2),
            "total_current_value": round(total_current_value, 2),
            "unrealized_pnl": round(total_current_value - total_cost, 2),
            "potential_if_all_win": round(total_potential_win, 2),
            "potential_if_all_lose": round(total_potential_loss, 2),
            "max_profit": round(total_potential_win - total_cost, 2),
            "max_loss": round(total_potential_loss - total_cost, 2),
            "total_fees_if_sold_now": round(total_fees_if_sold, 2),
            "total_fees_if_all_win": round(total_fees_if_won, 2),
            "positions": position_results,
        }


def calculate_effective_odds(market_price: float, fee_rate: float = POLYMARKET_FEE_RATE) -> dict:
    """
    Calculate effective odds accounting for fees.
    
    Args:
        market_price: Current market price (probability)
        fee_rate: Fee rate on profits
        
    Returns:
        Dictionary with odds analysis
    """
    # If you buy at market_price and win:
    # Gross profit per share = 1 - market_price
    # Fee = (1 - market_price) * fee_rate
    # Net profit = (1 - market_price) * (1 - fee_rate)
    # Net payout = market_price + net_profit = market_price + (1 - market_price) * (1 - fee_rate)
    # Net payout = 1 - (1 - market_price) * fee_rate
    
    gross_profit_per_share = 1 - market_price
    fee_per_share = gross_profit_per_share * fee_rate
    net_profit_per_share = gross_profit_per_share - fee_per_share
    
    # Effective probability needed to break even
    # E[net] = p * net_profit - (1-p) * market_price = 0
    # p * net_profit = (1-p) * market_price
    # p * net_profit + p * market_price = market_price
    # p = market_price / (net_profit + market_price)
    
    if net_profit_per_share + market_price > 0:
        break_even_probability = market_price / (net_profit_per_share + market_price)
    else:
        break_even_probability = 1.0
    
    # ROI if win
    roi_if_win = (net_profit_per_share / market_price * 100) if market_price > 0 else 0
    
    return {
        "market_price": round(market_price, 4),
        "implied_probability": round(market_price * 100, 2),
        "gross_profit_per_dollar": round(gross_profit_per_share / market_price, 4) if market_price > 0 else 0,
        "fee_per_dollar_wagered": round(fee_per_share / market_price, 4) if market_price > 0 else 0,
        "net_profit_per_dollar": round(net_profit_per_share / market_price, 4) if market_price > 0 else 0,
        "roi_if_win_percent": round(roi_if_win, 2),
        "break_even_probability": round(break_even_probability * 100, 2),
        "edge_needed": round((break_even_probability - market_price) * 100, 2),
    }


# Convenience functions
def quick_pnl(entry: float, exit: float, shares: float) -> TradeResult:
    """Quick P&L calculation."""
    calc = FeeCalculator()
    return calc.calculate_trade_result(entry, exit, shares)


def quick_win_pnl(entry: float, shares: float) -> TradeResult:
    """Quick P&L if position wins."""
    return quick_pnl(entry, 1.0, shares)


def quick_loss_pnl(entry: float, shares: float) -> TradeResult:
    """Quick P&L if position loses."""
    return quick_pnl(entry, 0.0, shares)
