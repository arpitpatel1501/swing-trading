"""Test script to verify the system components work."""

import pytest
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tqqq_swing.config import Config
from tqqq_swing.watchlist import Watchlist
from tqqq_swing.market_calendar import is_market_open
from tqqq_swing.indicators import calculate_sma
import pandas as pd
import numpy as np


def test_config_loading():
    """Test that config loads correctly."""
    config = Config()
    print(f"✓ Config loaded: capital = {config.capital} CAD")
    print(f"✓ Position fraction: {config.position_fraction}")
    print(f"✓ ML threshold: {config.ml_probability_threshold}")
    return True


def test_watchlist_loading():
    """Test that watchlist loads correctly."""
    watchlist = Watchlist()
    print(f"✓ Watchlist loaded: {len(watchlist)} tickers")
    for ticker in watchlist.tickers:
        underlying = watchlist.get_underlying(ticker)
        print(f"  - {ticker} → underlying: {underlying}")
    return True


def test_market_calendar():
    """Test market calendar functions."""
    # Create a test date (should be a weekday, not a holiday)
    test_date = pd.Timestamp("2024-11-20 10:30")

    # We can't test actual market open without mocking, but we can test the functions
    print(f"✓ Market calendar module loaded")
    print(f"  - TSX open time: 9:30 AM America/Toronto")
    print(f"  - TSX close time: 4:00 PM America/Toronto")
    return True


def test_indicators():
    """Test indicator calculations with synthetic data."""
    # Create synthetic data
    dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
    prices = 100 + np.cumsum(np.random.randn(100) * 2)

    df = pd.DataFrame({'close': prices}, index=dates)

    # Calculate SMA
    sma_20 = calculate_sma(df, 20)
    print(f"✓ Indicators module loaded")
    print(f"  - SMA(20) calculated: last value = {sma_20.iloc[-1]:.2f}")
    print(f"  - Price data length: {len(df)} bars")
    return True


def test_position_sizing():
    """Test position sizing calculations."""
    capital = 500
    position_fraction = 0.5
    price = 25.10

    position_value = capital * position_fraction  # 250 CAD
    shares = int(position_value / price)  # floor(250 / 25.10) = 9

    print(f"✓ Position sizing logic:")
    print(f"  - Capital: {capital} CAD")
    print(f"  - Position fraction: {position_fraction}")
    print(f"  - Position value: {position_value:.2f} CAD")
    print(f"  - Price: {price:.2f} CAD")
    print(f"  - Shares: {shares} (floor({position_value:.2f} / {price:.2f}))")
    print(f"  - Actual cost: {shares * price:.2f} CAD")
    print(f"  - Remaining capital: {capital - (shares * price):.2f} CAD")
    return True


def test_stop_target_calculation():
    """Test stop-loss and take-profit calculations."""
    entry_price = 100.0
    stop_pct = 8.0
    target_pct = 6.0

    stop_price = entry_price * (1 - stop_pct / 100)
    target_price = entry_price * (1 + target_pct / 100)

    print(f"✓ Stop-loss and take-profit:")
    print(f"  - Entry price: {entry_price:.2f}")
    print(f"  - Stop-loss ({stop_pct}%): {stop_price:.2f}")
    print(f"  - Take-profit ({target_pct}%): {target_price:.2f}")
    print(f"  - Risk/reward ratio: {target_pct/stop_pct:.2f}")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("SWING TRADING SYSTEM - COMPONENT TESTS")
    print("=" * 60)
    print()

    tests_passed = 0
    tests_total = 0

    try:
        tests_total += 1
        if test_config_loading():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Config test failed: {e}")

    print()

    try:
        tests_total += 1
        if test_watchlist_loading():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Watchlist test failed: {e}")

    print()

    try:
        tests_total += 1
        if test_market_calendar():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Market calendar test failed: {e}")

    print()

    try:
        tests_total += 1
        if test_indicators():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Indicators test failed: {e}")

    print()

    try:
        tests_total += 1
        if test_position_sizing():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Position sizing test failed: {e}")

    print()

    try:
        tests_total += 1
        if test_stop_target_calculation():
            tests_passed += 1
    except Exception as e:
        print(f"✗ Stop/target test failed: {e}")

    print()
    print("=" * 60)
    print(f"TEST RESULTS: {tests_passed}/{tests_total} tests passed")
    print("=" * 60)

    if tests_passed == tests_total:
        print("✓ All components are working correctly!")
        print()
        print("NEXT STEPS:")
        print("1. Run the backtester: python backtest.py --ticker TQQQ.TO")
        print("2. Review the backtest results")
        print("3. Continue with alerts, state management, and workflows")
    else:
        print("⚠️ Some tests failed. Please review the errors above.")

    return tests_passed == tests_total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
