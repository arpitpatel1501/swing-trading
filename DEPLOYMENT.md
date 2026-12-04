# Swing Trading Alert System - Project Complete ✅

**Date:** December 4, 2026  
**Status:** Ready for Deployment  
**Capital:** $500 CAD (configurable)  
**Watchlist:** TQQQ.TO (BetaPro 3x Nasdaq-100 Bull ETF)

---

## ✅ What's Been Built

### Core System
- ✅ **Config Management** - `config.yaml` with all tunable settings
- ✅ **Data Fetching** - yfinance with caching (TSX-listed tickers)
- ✅ **Indicators** - SMA, RSI, regime filter, pullback detection
- ✅ **Market Calendar** - TSX hours, holidays, DST handling
- ✅ **Strategy Engine** - Entry/exit rules with position sizing
- ✅ **ML Model** - Gradient boosting with walk-forward validation
- ✅ **News Sentiment** - Gemini API + VADER fallback
- ✅ **State Management** - Persistent positions & paper trading log
- ✅ **Alert System** - Telegram (primary) + ntfy.sh (optional)

### GitHub Actions Workflows
- ✅ **scan.yml** - Runs every 30 min during market hours
- ✅ **retrain.yml** - Weekly ML model retraining
- ✅ **backtest.yml** - Manual backtest trigger

### Testing & Documentation
- ✅ **Unit Tests** - 21 tests covering indicators, config, market calendar
- ✅ **Backtest Engine** - Full historical validation with metrics
- ✅ **README.md** - Comprehensive beginner-friendly guide
- ✅ **Glossary** - Plain-language explanations of all jargon

---

## 📋 Deployment Checklist

### 1. GitHub Setup
```bash
# Initialize git (if not already done)
cd /Users/vaishwipatel/Documents/Arpit/project/swing-trading
git add .
git commit -m "Initial commit: Swing trading alert system"
git remote add origin <your-github-repo-url>
git push -u origin main
```

### 2. Create Telegram Bot
1. Open Telegram, message **@BotFather**
2. Send `/newbot` and follow prompts
3. Save your bot token (looks like `123456789:ABC-DEF...`)
4. Start a chat with your bot (send `/start`)
5. Run: `python scripts/get_telegram_chat_id.py YOUR_BOT_TOKEN`
6. Save your chat ID

### 3. Add GitHub Secrets
Go to: **Your Repo → Settings → Secrets and variables → Actions**

Add these secrets:
- `TELEGRAM_BOT_TOKEN` - From BotFather
- `TELEGRAM_CHAT_ID` - From the helper script
- `NTFY_TOPIC` - (Optional) Your ntfy.sh topic
- `GEMINI_API_KEY` - (Optional) Google Gemini API key

### 4. Enable Actions
Go to **Actions** tab → Click "I understand my workflows, go ahead and enable them"

### 5. First Run
1. **Manual Backtest** (optional but recommended):
   - Go to **Actions → Backtest → Run workflow**
   - Review results in artifacts
   
2. **Train ML Model**:
   - Go to **Actions → Retrain ML Model → Run workflow**
   - Wait for completion (~5-10 min)

3. **Test Scanner**:
   - Go to **Actions → Scan → Run workflow**
   - Check your Telegram for a test alert

4. **Let it run automatically**:
   - Scanner runs every 30 minutes during TSX hours
   - You'll get alerts when signals change
   - Daily heartbeat at 3 PM ET

---

## 📊 Strategy Summary

### Entry Conditions (ALL must be true for BUY):
1. **Regime ON**: Close > 50-SMA > 200-SMA (on underlying QQQ)
2. **Pullback**: RSI(3) < 20 OR 2+ consecutive down days
3. **ML Confidence**: Probability > 55% (gradient boosting model)
4. **News Clear**: No risk_off sentiment with confidence > 60%
5. **Market Open**: Not in first 15 minutes of session

### Exit Conditions (FIRST to trigger):
1. **Take-Profit**: +6% gain from entry
2. **Stop-Loss**: -8% loss from entry
3. **Time Stop**: 5 trading days held
4. **Regime Change**: Trend turns bearish
5. **Bounce**: RSI(3) > 70 OR close > prior day's high

### Position Sizing:
- **Shares** = floor(capital × 0.5 / price)
- **Example**: $500 × 50% ÷ $25 = 10 shares ($250 position)
- **Max Loss**: 10 shares × ($25 - $23 stop) = $20

---

## 📁 Project Structure

```
swing-trading/
├── README.md                    ⭐ Start here
├── config.yaml                  🔧 All settings
├── watchlist.txt                📋 Tickers to scan
├── tickers.yaml                 🔗 Underlying mappings
├── requirements.txt             📦 Dependencies
├── LICENSE                      ⚖️  MIT + Disclaimer
├── .gitignore                   🚫 Ignored files
│
├── .github/workflows/           🤖 GitHub Actions
│   ├── scan.yml                 (every 30 min)
│   ├── retrain.yml              (weekly)
│   └── backtest.yml             (manual)
│
├── scripts/                     🛠️  Helper tools
│   └── get_telegram_chat_id.py
│
├── tqqq_swing/                  📊 Main package
│   ├── config.py                (load settings)
│   ├── watchlist.py             (load tickers)
│   ├── data.py                  (fetch prices)
│   ├── indicators.py            (SMA, RSI, etc.)
│   ├── market_calendar.py       (TSX hours)
│   ├── ml.py                    (gradient boosting)
│   ├── strategy.py              (trading rules)
│   ├── alerts.py                (Telegram + ntfy)
│   ├── state.py                 (positions, log)
│   ├── news.py                  (sentiment)
│   ├── scan.py                  (main scanner)
│   └── retrain.py               (ML retraining)
│
├── tests/                       ✅ Unit tests
│   ├── test_config.py
│   ├── test_indicators.py
│   └── test_market_calendar.py
│
├── state/                       💾 Auto-generated
│   ├── state.json               (committed by bot)
│   ├── signal_log.csv           (paper trading)
│   └── cache/                   (price data)
│
├── models/                      🧠 ML models
│   └── model_*.pkl              (committed by bot)
│
└── backtest_reports/            📈 Backtest outputs
```

---

## 🎯 Next Steps

### Immediate (Today):
1. ✅ Review this summary
2. ⬜ Push code to GitHub
3. ⬜ Set up Telegram bot
4. ⬜ Add GitHub secrets
5. ⬜ Enable Actions
6. ⬜ Run first backtest

### This Week:
7. ⬜ Run initial ML model training
8. ⬜ Test scanner with `--dry-run` flag
9. ⬜ Verify Telegram alerts work
10. ⬜ Review first few real-time signals

### First Month (Paper Trading):
11. ⬜ Track all signals in spreadsheet
12. ⬜ Compare to manual analysis
13. ⬜ Tune `config.yaml` if needed
14. ⬜ Monitor ML model accuracy
15. ⬜ Check alert timing (not too early/late)

### Before Real Money:
16. ⬜ 1-2 months of paper trading results
17. ⬜ Win rate > 50%, profit factor > 1.5
18. ⬜ Comfortable with max drawdown
19. ⬜ Understand all risks (leverage, decay, etc.)
20. ⬜ Start with minimal capital ($100-200)

---

## 🔍 Key Files to Customize

### For You to Edit:
- **config.yaml** - Change `capital` when it changes
- **watchlist.txt** - Add more tickers here
- **tickers.yaml** - Map leveraged ETFs to underlying

### Auto-Updated by Bot:
- **state/state.json** - Current positions
- **state/signal_log.csv** - Trade history
- **models/model_*.pkl** - ML models

### Never Edit (Generated):
- **state/cache/** - Price data cache
- **backtest_reports/** - Backtest outputs

---

## ⚠️ Important Reminders

1. **This is NOT auto-trading** - You must manually place trades
2. **Leveraged ETFs decay** - TQQQ loses value in choppy markets
3. **Data is delayed** - ~15 minutes behind real-time
4. **Past ≠ Future** - Backtest results don't guarantee profits
5. **Paper trade first** - 1-2 months before real money
6. **Start small** - Test with minimal capital
7. **Know the risks** - You can lose your entire investment
8. **Tax implications** - Frequent trading may have tax consequences
9. **Not financial advice** - This is educational only
10. **Your responsibility** - Only you decide to trade

---

## 📞 Support & Resources

### Documentation:
- **README.md** - Full setup guide
- **Glossary** - Plain-language definitions
- **Strategy Workflow** - Step-by-step decision process

### Commands:
```bash
# Test scanner (dry run)
python -m tqqq_swing.scan --dry-run

# Backtest one ticker
python backtest.py --ticker TQQQ.TO

# Check if market is open
python -c "from tqqq_swing.market_calendar import is_market_open; print(is_market_open())"

# Run all tests
pytest tests/ -v
```

### Troubleshooting:
- No alerts? Check GitHub secrets
- Wrong market hours? Check TSX holiday calendar
- Model not loading? Run retrain workflow first
- Data failures? Check yfinance rate limits

---

## 🎉 You're Ready!

The system is complete and ready for deployment. Follow the checklist above, paper trade for 1-2 months, and only then consider using real money.

**Good luck, and trade responsibly!** 🚀

---

**Built with:** Python 3.11, yfinance, scikit-learn, pandas, numpy, matplotlib  
**License:** MIT + Disclaimer  
**Version:** 0.1.0  
**Last Updated:** December 4, 2026
