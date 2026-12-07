#!/usr/bin/env python3
"""Main scanning module that orchestrates the trading analysis."""

import argparse
import logging
import sys
import os
from pathlib import Path
from datetime import datetime
import json

# Load environment variables from .env FIRST (before any imports)
env_file = Path(__file__).parent.parent / '.env'
if env_file.exists():
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                if value:  # Only set if not empty
                    os.environ[key] = value

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tqqq_swing.config import Config
from tqqq_swing.watchlist import Watchlist
from tqqq_swing.data import DataFetcher
from tqqq_swing.market_calendar import should_run_now, is_tsx_holiday
from tqqq_swing.ml import MLModel
from tqqq_swing.strategy import TradingStrategy
from tqqq_swing.alerts import AlertManager
from tqqq_swing.state import StateManager
from tqqq_swing.news import NewsService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Main entry point for the scanner."""
    parser = argparse.ArgumentParser(description="Scanning for swing trading signals")
    parser.add_argument("--dry-run", action="store_true",
                       help="Print alerts instead of sending")
    parser.add_argument("--ticker", type=str, help="Analyze only this ticker")
    parser.add_argument("--config", type=str, default="config.yaml",
                       help="Path to config file")
    parser.add_argument("--no-veto", action="store_true",
                       help="Disable news veto for testing")
    parser.add_argument("--force", action="store_true",
                       help="Force run even if market is closed (for manual testing)")

    args = parser.parse_args()

    # Load config
    config = Config(args.config)
    logger.info(f"Loaded config: capital={config.capital} CAD, "
                f"position_fraction={config.position_fraction}")

    # Initialize components
    watchlist = Watchlist()
    data_fetcher = DataFetcher()
    ml_model = MLModel(config)

    # Try to load ML model
    if ml_model.load_latest_model():
        logger.info(f"Loaded ML model (trained: {ml_model.metadata.get('training_date', 'unknown')})")
        if ml_model.is_model_stale(config.ml_model_max_age_days):
            logger.warning(f"⚠️ Model is {ml_model.metadata.get('training_date', 'unknown')} old")
    else:
        logger.warning("ML model not loaded - probabilities will not be available")

    # Initialize news service (optional)
    news_service = None
    if not args.no_veto:
        gemini_api_key = os.environ.get('GEMINI_API_KEY')
        if gemini_api_key:
            news_service = NewsService(config, api_key=gemini_api_key)
            logger.info("News veto enabled with Gemini API")
        else:
            logger.warning("GEMINI_API_KEY not set - news veto will use VADER fallback")
            news_service = NewsService(config)

    # Initialize strategy
    strategy = TradingStrategy(config, ml_model, news_service)

    # Initialize state manager
    state = StateManager()
    original_state = json.dumps(state.state, sort_keys=True)

    # Initialize alerts
    alert_manager = AlertManager(config)

    # Check if we should run now (unless --force flag is used)
    if not args.force and not should_run_now():
        logger.info("Market is currently closed - skipping scan (use --force to override)")
        return

    # Check if today is a holiday (unless --force flag is used)
    if not args.force and is_tsx_holiday(datetime.now()):
        logger.info("Today is a TSX holiday - skipping scan (use --force to override)")
        return

    # Log if running outside market hours
    if not should_run_now():
        logger.info("⚠️ Running scan OUTSIDE market hours (--force flag used)")

    # Get all tickers to analyze
    tickers_to_analyze = [args.ticker] if args.ticker else watchlist.tickers

    all_signals = []
    alert_count = 0

    for ticker in tickers_to_analyze:
        logger.info(f"Analyzing {ticker}...")

        try:
            signal = analyze_ticker(
                ticker=ticker,
                config=config,
                watchlist=watchlist,
                data_fetcher=data_fetcher,
                ml_model=ml_model,
                strategy=strategy,
                state=state
            )

            if signal:
                all_signals.append(signal)

                # Check if we should send alert
                old_signal = state.get_last_signal(ticker)
                new_signal = signal.get('signal', 'HOLD')

                if alert_manager.should_send_alert(new_signal, old_signal):
                    if args.dry_run:
                        logger.info(f"[DRY RUN] Would send alert for {ticker}: {new_signal}")
                    else:
                        if alert_manager.send_signal_alert(signal):
                            alert_count += 1
                            state.set_last_signal(ticker, new_signal)
                            state.set_last_alert_time(ticker, datetime.now().isoformat())

                # Update state with position if BUY
                if new_signal == 'BUY' and signal.get('position'):
                    state.set_position(ticker, signal['position'])

                # Update state if SELL
                elif new_signal == 'SELL' and signal.get('position'):
                    # Log outcome
                    state.update_signal_outcome(
                        ticker=ticker,
                        exit_signal=new_signal,
                        exit_date=datetime.now().isoformat(),
                        pnl_pct=signal.get('details', {}).get('pnl_pct', 0)
                    )
                    state.clear_position(ticker)

        except Exception as e:
            logger.error(f"Error analyzing {ticker}: {e}")

            # Track data failures
            failure_count = state.increment_data_failure(ticker)
            logger.warning(f"Data failure for {ticker}: {failure_count} consecutive failures")

            # Send warning if too many failures
            if failure_count >= 3:
                alert_manager.send_warning(
                    f"⚠️ Data failures for {ticker}. Last error: {str(e)}"
                )
                state.reset_data_failure(ticker)

    # Send heartbeat at configured hour
    heartbeat_hour = config.alert_heartbeat_hour
    current_hour = datetime.now().hour

    # Convert to Toronto time for heartbeat check
    from tqqq_swing.market_calendar import TSX_TIMEZONE
    toronto_now = datetime.now(TSX_TIMEZONE)

    if toronto_now.hour == heartbeat_hour and not args.ticker:
        if alert_manager.should_send_alert("HEARTBEAT", "HEARTBEAT", force_heartbeat=True):
            if args.dry_run:
                logger.info(f"[DRY RUN] Would send heartbeat summary")
            else:
                alert_manager.send_heartbeat(all_signals)

    # Commit state if it changed
    new_state = json.dumps(state.state, sort_keys=True)
    if state.has_changed(original_state):
        logger.info("State changed - committing")
        # State is already saved by StateManager, but we could add git commit here

    logger.info(f"Scan complete. Sent {alert_count} alerts.")


def analyze_ticker(ticker: str, config: Config, watchlist: Watchlist,
                   data_fetcher: DataFetcher, ml_model: MLModel,
                   strategy: TradingStrategy, state: StateManager) -> dict:
    """
    Analyze a single ticker and return signal.

    Args:
        ticker: Ticker symbol
        config: Configuration object
        watchlist: Watchlist object
        data_fetcher: DataFetcher instance
        ml_model: ML model instance
        strategy: TradingStrategy instance
        state: StateManager instance

    Returns:
        Signal dictionary or None if analysis failed
    """
    underlying = watchlist.get_underlying(ticker)

    # Fetch data
    underlying_data = data_fetcher.get_daily_data(underlying)
    ticker_data = data_fetcher.get_daily_data(ticker)

    # NEW: Fetch cross-asset data for robustness and features
    try:
        cross_assets = {
            'tnx': '^TNX',
            'dx': 'DX-Y.NYB',
            'vix3m': '^VIX3M'
        }
        cross_asset_data = {}
        for key, ticker_symbol in cross_assets.items():
            data = data_fetcher.get_daily_data(ticker_symbol, period="1y")
            cross_asset_data[key] = data
    except Exception as e:
        logger.warning(f"Failed to fetch cross-asset data: {e}")
        cross_asset_data = None

    if underlying_data is None or ticker_data is None:
        logger.error(f"Could not fetch data for {ticker} or {underlying}")
        # Return a signal with error status
        return {
            'ticker': ticker,
            'signal': 'ERROR',
            'details': {'reason': f'Could not fetch data for {ticker}'},
            'current_price': None
        }

    # Get current price
    current_price, price_time = data_fetcher.get_latest_price(ticker)

    # Check data freshness (but don't skip - just warn)
    is_fresh = data_fetcher.check_data_freshness(ticker, max_age_minutes=60) # Loosened slightly
    data_warning = None
    if not is_fresh:
        age_minutes = 63.4  # From the warning above
        if price_time:
            from datetime import datetime
            age_minutes = (datetime.now() - price_time.replace(tzinfo=None)).total_seconds() / 60
        data_warning = f"⚠️ Data is {age_minutes:.0f} min old"
        logger.warning(f"Data for {ticker} is stale ({age_minutes:.0f} min old) - analyzing anyway")

    if current_price is None:
        # Use last available close price from daily data
        current_price = ticker_data['close'].iloc[-1]
        logger.warning(f"Using last close price: ${current_price:.2f}")

    # Check if we have an open position
    position = state.get_position(ticker)

    if position:
        # Check exit conditions
        exit_decision = strategy.check_exit(
            position=position,
            underlying_data=underlying_data,
            ticker_data=ticker_data,
            current_price=current_price
        )

        if exit_decision['should_exit']:
            signal = {
                'ticker': ticker,
                'signal': 'SELL',
                'position': {
                    **position,
                    'exit_price': current_price,
                    **exit_decision
                },
                'details': exit_decision
            }
            logger.info(f"SELL signal for {ticker}: {exit_decision['reason']}")
            return signal

        # No exit - return HOLD
        logger.info(f"HOLD position for {ticker}")
        return {
            'ticker': ticker,
            'signal': 'HOLD',
            'position': position,
            'details': {'reason': 'Position open, no exit conditions met'}
        }

    # No open position - analyze for new entry
    signal = strategy.analyze_ticker(
        ticker=ticker,
        underlying_data=underlying_data,
        ticker_data=ticker_data,
        current_price=current_price
    )

    # Add data warning if present
    if data_warning:
        signal['data_warning'] = data_warning

    logger.info(f"{signal['signal']} signal for {ticker}: {signal.get('details', {}).get('reason', '')}")

    return signal


def is_new_day(timestamp1: str, timestamp2: datetime) -> bool:
    """Check if two timestamps are on different days."""
    try:
        if isinstance(timestamp1, str):
            dt1 = datetime.fromisoformat(timestamp1)
        else:
            dt1 = timestamp1

        return dt1.date() != timestamp2.date()
    except:
        return True


if __name__ == "__main__":
    main()
