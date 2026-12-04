# Swing Trading Alert System

An automated system that analyzes stocks/ETFs and sends BUY/SELL/HOLD alerts via Telegram. **It does NOT place trades automatically** — you decide whether to act on each alert.

## What This Project Does

| ✅ Does | ❌ Does NOT |
|---------|-------------|
| Analyzes watchlist tickers (default: TQQQ.TO) | Place trades automatically |
| Runs every 30 min during TSX market hours | Guarantee profits |
| Sends Telegram alerts with position sizing | Manage your brokerage account |
| Uses regime filter + pullback + ML + news veto | Predict the future perfectly |
| Includes backtester for historical validation | Replace your own judgment |

---

## Quick Start

### 1. Create GitHub Repository
```bash
# Clone this repo or create a new one
git clone <your-repo>
cd swing-trading
```

### 2. Create Telegram Bot
1. Open Telegram and message **@BotFather**
2. Send `/newbot` and follow prompts
3. Save the **bot token** (looks like `123456789:ABC-DEF...`)

### 3. Get Your Chat ID
```bash
# Replace YOUR_BOT_TOKEN with your actual token
python scripts/get_telegram_chat_id.py YOUR_BOT_TOKEN
```
- Message your bot `/start` first
- Run the script — it will show your chat ID (e.g., `123456789`)

### 4. Add GitHub Secrets
Go to your repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret Name | Value | Required? |
|-------------|-------|-----------|
| `TELEGRAM_BOT_TOKEN` | Your bot token from BotFather | ✅ Yes |
| `TELEGRAM_CHAT_ID` | Your chat ID from step 3 | ✅ Yes |
| `NTFY_TOPIC` | Your ntfy.sh topic (optional) | ❌ No |
| `GEMINI_API_KEY` | Google Gemini API key (optional) | ❌ No |

### 5. Enable GitHub Actions
Go to **Actions** tab → Enable workflows if prompted.

### 6. Run First Backtest
Go to **Actions → Backtest → Run workflow** to validate the strategy.

### 7. Turn On Scheduled Scan
The **Scan** workflow runs automatically every 30 minutes during market hours.

---

## Configuration

### Changing Your Capital
Edit `config.yaml`:
```yaml
capital: 500        # Your total trading capital in CAD
position_fraction: 0.5  # Use 50% of capital per trade
```

**Example: With $1000 capital and 50% fraction:**
- Position value = $500
- At $25/share → 20 shares
- Stop loss ($8% below) → max loss ~$80

### Adding More Tickers
1. Edit `watchlist.txt`:
   ```
   TQQQ.TO
   SPY
   QQQ
   ```
2. Optionally add underlying mappings in `tickers.yaml`:
   ```yaml
   TQQQ.TO: QQQ
   # SPY and QQQ use themselves as underlying (default)
   ```

---

## File Structure

```
swing-trading/
├── config.yaml              # All tunable settings
├── watchlist.txt            # Tickers to analyze (one per line)
├── tickers.yaml             # Ticker → underlying mappings
├── requirements.txt         # Python dependencies
├── backtest.py              # Backtesting engine
├── demo_system.py           # System demonstration
├── test_system.py           # Component tests
├── README.md                # This file
├── .github/workflows/
│   ├── scan.yml             # 30-min market scanner
│   ├── retrain.yml          # Weekly ML retraining
│   └── backtest.yml         # Manual backtest
├── scripts/
│   └── get_telegram_chat_id.py
├── tqqq_swing/
│   ├── __init__.py
│   ├── config.py            # Config loader
│   ├── watchlist.py         # Watchlist loader
│   ├── data.py              # yfinance data + caching
│   ├── indicators.py        # SMA, RSI, regime, pullback
│   ├── market_calendar.py   # TSX hours + holidays
│   ├── ml.py                # Gradient boosting + walk-forward
│   ├── strategy.py          # Trading rules
│   ├── alerts.py            # Telegram + ntfy alerts
│   ├── state.py             # State + paper trading log
│   ├── news.py              # News sentiment veto
│   ├── scan.py              # Main scanner module
│   └── retrain.py           # Model retraining
├── tests/
│   ├── test_config.py
│   ├── test_indicators.py
│   └── test_market_calendar.py
├── state/                   # Auto-generated (committed by bot)
│   ├── state.json           # Positions, signals, failures
│   ├── signal_log.csv       # Paper trading log
│   └── cache/               # Cached price data
├── models/                  # ML models (committed by bot)
└── backtest_reports/        # Backtest outputs
```

---

## How It Works: Signal Generation Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    DAILY SCANNER (every 30 min)            │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  1. FETCH DATA                                              │
│     • Underlying (QQQ) daily data for regime/indicators    │
│     • Ticker (TQQQ.TO) daily for entry/exit prices         │
│     • VIX daily for ML features                             │
│     • 30-min intraday for current price                     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  2. REGIME FILTER (Underlying: QQQ)                         │
│     ✅ CLOSE > 50-day SMA AND 50-day SMA > 200-day SMA      │
│     → Regime ON (allow BUY) / OFF (force SELL/CASH)        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  3. PULLBACK CHECK (Underlying)                             │
│     ✅ RSI(3) < 20  OR  2+ consecutive down days           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  4. ML PROBABILITY (Gradient Boosting)                      │
│     • Features: 1/3/5-day returns, volatility, SMA dist,   │
│       RSI, VIX, day of week                                 │
│     • Target: Underlying up over next 2 days               │
│     ✅ Probability > 55% (configurable)                     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  5. NEWS VETO (Optional)                                    │
│     • Fetch Google News RSS (Nasdaq, Fed, CPI, NVDA...)    │
│     • Gemini API or VADER keyword sentiment                │
│     🚫 VETO if risk_off + confidence > 60%                 │
│     ⚠️ Major event days (FOMC, CPI, Jobs) also veto        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  6. POSITION SIZING                                         │
│     shares = floor(capital × position_fraction / price)    │
│     Shows: shares, entry, stop, target, max dollar loss    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  7. SEND ALERT                                              │
│     Telegram (primary) + ntfy.sh (optional)                │
│     Only on signal change + daily 3 PM heartbeat           │
└─────────────────────────────────────────────────────────────┘
```

---

## Signal Meanings & Actions

| Signal | Meaning | What You Should Do |
|--------|---------|-------------------|
| **BUY** | All entry conditions met | Consider buying ~N shares at shown price |
| **SELL** | Exit condition hit | Consider selling your position |
| **HOLD** | Position open, no exit yet | Do nothing, keep holding |
| **CASH** | Regime turned OFF | Close any position, stay in cash |

### Example Alerts

**BUY Alert:**
```
📈 *BUY TQQQ.TO*

💰 ~9 shares near $25.10
   (about $226 of your $500)

📉 Stop $23.09 (max loss about $18)
🎯 Target $26.61

📊 Nasdaq is above its 50/200-day trend, short-term oversold (RSI=18)
🧠 Model confidence 62%

_Not financial advice. Trade at your own risk._
```

**SELL Alert:**
```
📉 *SELL TQQQ.TO*

💰 9 shares at $26.61
   P&L: +6.0% ($+13.60)

📋 Reason: Hit take-profit at 6.0%

_Not financial advice._
```

**Daily Heartbeat (3 PM ET):**
```
📊 *Daily Heartbeat - 2024-11-20*

👀 Watchlist: TQQQ.TO
📈 Open positions: 1
⏰ Scan time: 20:30 UTC

_Not financial advice._
```

---

## Glossary

| Term | Plain English Explanation |
|------|--------------------------|
| **Swing Trading** | Holding positions for a few days to weeks (not minutes, not years) |
| **Leveraged ETF** | ETF that aims for 2x/3x daily returns of an index (resets daily) |
| **3x Daily Reset** | TQQQ.TO aims for 3× Nasdaq-100 return *each day*; resets next morning |
| **Volatility Decay** | Leveraged ETFs lose value in choppy markets due to daily rebalancing |
| **SMA (Simple Moving Average)** | Average price over N days; 50-day = medium trend, 200-day = long trend |
| **RSI (Relative Strength Index)** | Momentum oscillator 0-100; <30 oversold, >70 overbought |
| **Regime Filter** | Only trade when long-term trend is bullish (price > 50-SMA > 200-SMA) |
| **Pullback** | Temporary dip in an uptrend; we buy the dip (RSI<20 or 2+ down days) |
| **Stop-Loss** | Auto-exit if price drops 8% from entry (limits losses) |
| **Take-Profit** | Auto-exit if price rises 6% from entry (locks gains) |
| **Time Stop** | Force exit after 5 trading days (prevents stale positions) |
| **Position Sizing** | How many shares to buy based on your capital (never all-in) |
| **Slippage** | Price difference between expected and actual fill (we assume 0.1%) |
| **Commission** | Broker fee per trade (we assume $5 CAD) |
| **Backtest** | Running strategy on past data to see how it *would have* performed |
| **In-Sample** | Data used to train/optimize the model |
| **Out-of-Sample** | Fresh data not seen during training (real test) |
| **Walk-Forward Validation** | Train on past → test on future → roll forward (no lookahead bias) |
| **Overfitting** | Model memorizes noise instead of patterns; fails on new data |
| **Lookahead Bias** | Using future data to make past decisions (cheating) |
| **Drawdown** | Peak-to-trough decline; max drawdown = worst historical loss |
| **Win Rate** | % of trades that made money |
| **CAGR** | Compound Annual Growth Rate (annualized return) |
| **Confidence/Probability** | ML model's estimated chance the trade works (0-100%) |
| **Calibration** | Does 60% confidence mean 60% win rate? (should match) |
| **News Veto** | Block BUY if sentiment is negative (can't force a BUY) |
| **Paper Trading** | Simulated trading without real money (our signal_log.csv) |
| **Cron/UTC** | GitHub runs on UTC time; we convert to Toronto market hours |

---

## Known Limitations

⚠️ **Please understand these before using real money:**

1. **Delayed Data**: yfinance data is ~15 min delayed; real-time prices differ
2. **GitHub Cron Delay**: Scheduled runs can be 5-15 minutes late
3. **Volatility Decay**: 3x leveraged ETFs lose value in sideways/choppy markets
4. **Past ≠ Future**: Backtest results do not predict future performance
5. **Free Tier Limits**: yfinance, Telegram, GitHub Actions have rate limits
6. **No Slippage Guarantee**: Real fills may be worse than backtest assumes
7. **Model Drift**: ML model degrades over time; weekly retraining helps
8. **Holiday Calendar**: Hardcoded TSX holidays; may need updates
9. **Single Position**: Default config only allows 1 open position at a time
10. **Tax Implications**: Frequent trading may have tax consequences

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| No Telegram alerts | Check `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` secrets |
| "Market closed" but it's open | Check TSX holidays in `market_calendar.py` |
| Model not loading | Run **Retrain** workflow first |
| Too many data failures | Check yfinance rate limits; add delays |
| Backtest fails | Ensure enough history (>2 years) for tickers |

### Debug Commands
```bash
# Test scan locally
python -m tqqq_swing.scan --dry-run

# Test single ticker
python -m tqqq_swing.scan --dry-run --ticker TQQQ.TO

# Test backtest
python backtest.py --ticker TQQQ.TO

# Check market hours
python -c "from tqqq_swing.market_calendar import is_market_open; print(is_market_open())"
```

---

## Paper Trading Checklist (1-2 Months Before Real Money)

### Week 1-2: System Validation
- [ ] Telegram alerts arriving correctly
- [ ] Position sizing math matches your capital
- [ ] No duplicate alerts (only on signal change)
- [ ] Daily heartbeat at 3 PM ET
- [ ] State commits to repo automatically

### Week 3-4: Strategy Validation
- [ ] Compare alerts to manual chart analysis
- [ ] Verify regime filter matches your view
- [ ] Check ML confidence aligns with market
- [ ] Review news veto triggers
- [ ] Confirm exit logic works (stop, target, time)

### Month 2: Performance Tracking
- [ ] Paper trade every signal (record in spreadsheet)
- [ ] Track: entry, exit, P&L, hold days
- [ ] Compare to buy-and-hold benchmark
- [ ] Calculate actual win rate, avg win/loss
- [ ] Check max drawdown tolerance

### Go/No-Go Decision
| Metric | Green Light | Yellow Light | Red Light |
|--------|-------------|--------------|-----------|
| Win Rate | >55% | 45-55% | <45% |
| Profit Factor | >1.5 | 1.0-1.5 | <1.0 |
| Max Drawdown | <15% | 15-25% | >25% |
| Outperformance | >0% | -5% to 0% | <-5% |
| Consistency | Monthly profits | Some losing months | Frequent large losses |

**Only proceed with real money if you're comfortable with the paper trading results AND understand the risks.**

---

## License

MIT License — Use at your own risk. Not financial advice.

---

## Disclaimer

> **This software is for educational and research purposes only.**
> 
> Trading leveraged ETFs involves substantial risk of loss and is not suitable for all investors. Past performance does not guarantee future results. The author is not responsible for any financial losses incurred from using this system. Always do your own research and consider consulting a financial advisor.