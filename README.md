# 🤖 Polymarket Fee Bot

A bot that tracks large trades on [Polymarket](https://polymarket.com) and posts updates to Twitter/X with **accurate fee-adjusted P&L calculations**.

## 📊 Features

- **Real-time trade monitoring** - Tracks large trades across all Polymarket markets
- **Fee-accurate P&L** - Calculates true profit/loss accounting for Polymarket's 2% fee on winnings
- **Twitter/X integration** - Posts formatted updates about significant trades
- **Whale tracking** - Optional tracking of specific wallet addresses
- **Effective odds calculator** - Shows the true break-even probability after fees

## 💰 Understanding Polymarket Fees

Polymarket charges a **2% fee on NET WINNINGS only**:

- ✅ Fee is charged on **profits**, not total payout
- ✅ **No fee** on losing positions
- ✅ Fee is deducted automatically when a market resolves

### Example

```
Buy 1000 YES shares at $0.40 = $400 cost

If YES wins:
  Gross payout: $1,000
  Gross profit: $600
  Fee (2%): $12
  Net profit: $588 (+147% ROI)

If NO wins:
  Loss: $400 (no fee charged)
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your settings
```

### 3. Run the Bot

```bash
# Dry run mode (no Twitter posting)
python run_bot.py

# With live Twitter posting
python run_bot.py --live

# Custom settings
python run_bot.py --min-trade 5000 --interval 30
```

## 📁 Project Structure

```
polymarket-fee-bot/
├── src/
│   ├── __init__.py
│   ├── config.py           # Configuration management
│   ├── polymarket_api.py   # Polymarket API client
│   ├── fee_calculator.py   # Fee-adjusted P&L calculations
│   ├── trade_tracker.py    # Trade monitoring and alerts
│   ├── twitter_poster.py   # Twitter/X posting
│   └── bot.py              # Main bot orchestration
├── examples/
│   ├── fee_calculator_demo.py  # Fee calculation examples
│   ├── track_markets.py        # Fetch active markets
│   └── simulate_trades.py      # Test trade alerts
├── .env.example            # Environment template
├── requirements.txt        # Python dependencies
├── run_bot.py              # Main entry point
└── README.md
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `MIN_TRADE_SIZE_USD` | Minimum trade size to track | `1000` |
| `POLLING_INTERVAL_SECONDS` | How often to check for trades | `60` |
| `ENABLE_TWITTER_POSTING` | Enable live Twitter posting | `false` |
| `TRACKED_WALLETS` | Comma-separated wallet addresses | (empty) |

### Twitter API Setup

To post to Twitter, you need API credentials:

1. Go to [developer.twitter.com](https://developer.twitter.com)
2. Create a new project and app
3. Generate API keys and access tokens
4. Add to your `.env` file:

```env
TWITTER_API_KEY=your_api_key
TWITTER_API_SECRET=your_api_secret
TWITTER_ACCESS_TOKEN=your_access_token
TWITTER_ACCESS_SECRET=your_access_secret
TWITTER_BEARER_TOKEN=your_bearer_token
ENABLE_TWITTER_POSTING=true
```

## 📚 Usage Examples

### Calculate P&L with Fees

```python
from src.fee_calculator import FeeCalculator

calc = FeeCalculator()

# Calculate potential P&L for a trade
result = calc.calculate_potential_payout(
    entry_price=0.40,  # 40 cents per share
    shares=1000,
    win=True
)

print(f"Net profit if wins: ${result.net_profit:.2f}")
print(f"Fee: ${result.fee_amount:.2f}")
print(f"ROI: {result.roi_percent:.1f}%")
```

### Analyze Effective Odds

```python
from src.fee_calculator import calculate_effective_odds

odds = calculate_effective_odds(0.40)  # 40% market probability

print(f"Implied probability: {odds['implied_probability']:.1f}%")
print(f"Break-even probability: {odds['break_even_probability']:.1f}%")
print(f"Edge needed: {odds['edge_needed']:.2f}%")
```

### Fetch Markets

```python
import asyncio
from src.polymarket_api import PolymarketAPI

async def main():
    api = PolymarketAPI()
    markets = await api.get_markets(limit=10)
    
    for market in markets:
        print(f"{market.question}")
        print(f"  YES: {market.yes_price:.0%} | NO: {market.no_price:.0%}")
    
    await api.close()

asyncio.run(main())
```

## 🐋 Whale Tracking

Track specific wallet addresses:

```env
TRACKED_WALLETS=0x123...abc,0x456...def
```

When these wallets trade, you'll get enhanced alerts.

## 📱 Sample Tweet Output

```
🟢 $25,000 Yes @ 65%
📊 Will Bitcoin reach $100,000 by December 2024?
💰 If wins: +$13,230 (+53%) after fees
❌ If loses: -$25,000

#Polymarket #PredictionMarkets
```

## 🧪 Testing

Run the simulation to see how alerts look:

```bash
python examples/simulate_trades.py
```

Run the fee calculator demo:

```bash
python examples/fee_calculator_demo.py
```

## ⚠️ Disclaimer

This bot is for informational purposes only. It is not financial advice. Trading on prediction markets involves risk. Always do your own research before trading.

## 📄 License

MIT License - feel free to use and modify.

## 🤝 Contributing

Contributions welcome! Please open an issue or PR.
