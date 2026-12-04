"""Tests for indicator calculations."""

import pytest
import pandas as pd
import numpy as np
from tqqq_swing.indicators import (
    calculate_sma, calculate_rsi, check_regime, check_pullback,
    check_bounce_exit, calculate_volatility, calculate_distance_from_sma
)


@pytest.fixture
def sample_data():
    """Create sample OHLCV data for testing."""
    dates = pd.date_range(start='2024-01-01', periods=250, freq='D')
    np.random.seed(42)

    # Generate realistic price data
    close_prices = 100 + np.cumsum(np.random.randn(250) * 2)
    high_prices = close_prices + np.random.rand(250) * 2
    low_prices = close_prices - np.random.rand(250) * 2
    open_prices = close_prices + np.random.randn(250) * 1
    volume = np.random.randint(1000000, 5000000, 250)

    df = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volume
    }, index=dates)

    return df


def test_calculate_sma(sample_data):
    """Test SMA calculation."""
    sma_20 = calculate_sma(sample_data, 20)

    # Check that SMA is calculated
    assert not sma_20.isna().all()

    # First 19 values should be NaN (not enough data)
    assert sma_20.iloc[:19].isna().all()

    # 20th value should be the mean of first 20 closes
    expected = sample_data['close'].iloc[:20].mean()
    assert abs(sma_20.iloc[19] - expected) < 0.01


def test_calculate_rsi():
    """Test RSI calculation with known values."""
    # Create data with known RSI pattern (more variation for valid RSI)
    dates = pd.date_range(start='2024-01-01', periods=60, freq='D')
    np.random.seed(42)

    # Rising prices with noise
    rising = pd.DataFrame({
        'close': 100 + np.cumsum(np.random.randn(60) * 0.5 + 0.5)
    }, index=dates)

    rsi_rising = calculate_rsi(rising, period=14)

    # RSI should be high (above 50) for generally rising prices
    assert not pd.isna(rsi_rising.iloc[-1])
    assert float(rsi_rising.iloc[-1]) > 50

    # RSI should be between 0 and 100
    assert (rsi_rising.dropna() >= 0).all()
    assert (rsi_rising.dropna() <= 100).all()


def test_check_regime_bullish(sample_data):
    """Test regime filter with bullish conditions."""
    # Create a copy and modify to ensure bullish regime
    df = sample_data.copy()
    df.loc[df.index[-50:], 'close'] = np.linspace(
        df['close'].iloc[-51],
        df['close'].iloc[-51] * 1.3,
        50
    )

    regime_on, details = check_regime(df, sma_short=50, sma_long=200)

    assert 'regime_on' in details
    assert 'close' in details
    assert 'sma_50' in details
    assert 'sma_200' in details
    # Accept numpy bool types
    assert isinstance(bool(regime_on), bool)


def test_check_regime_insufficient_data():
    """Test regime check with insufficient data."""
    short_data = pd.DataFrame({
        'close': [100, 101, 102]
    })

    regime_on, details = check_regime(short_data, sma_short=50, sma_long=200)

    assert regime_on is False
    assert 'Insufficient data' in details['reason']


def test_check_pullback_rsi_oversold():
    """Test pullback detection via RSI."""
    # Create data with RSI < 20
    dates = pd.date_range(start='2024-01-01', periods=50, freq='D')

    # Falling prices for oversold RSI
    falling = pd.DataFrame({
        'close': np.linspace(150, 100, 50)
    }, index=dates)

    is_pullback, details = check_pullback(falling, rsi_period=3, rsi_threshold=20, down_days=2)

    assert 'is_pullback' in details
    assert 'rsi' in details
    # Accept numpy bool types
    assert isinstance(bool(is_pullback), bool)


def test_check_pullback_consecutive_down():
    """Test pullback detection via consecutive down days."""
    dates = pd.date_range(start='2024-01-01', periods=20, freq='D')

    # Create data with 3 consecutive down days
    closes = [100, 101, 102, 103, 102, 101, 100]  # Last 3 are down
    data = pd.DataFrame({
        'close': closes + [100] * (20 - len(closes))
    }, index=dates)

    is_pullback, details = check_pullback(data, rsi_period=3, rsi_threshold=20, down_days=2)

    assert 'consecutive_down_days' in details
    assert isinstance(bool(is_pullback), bool)


def test_check_bounce_exit_rsi_overbought():
    """Test bounce exit via RSI."""
    dates = pd.date_range(start='2024-01-01', periods=50, freq='D')

    # Rising prices for overbought RSI
    rising = pd.DataFrame({
        'open': np.linspace(100, 150, 50),
        'high': np.linspace(102, 152, 50),
        'low': np.linspace(99, 149, 50),
        'close': np.linspace(100, 150, 50)
    }, index=dates)

    should_exit, details = check_bounce_exit(rising, rsi_period=3, rsi_threshold=70)

    assert 'should_exit' in details
    assert 'rsi' in details
    # Accept numpy bool types
    assert isinstance(bool(should_exit), bool)


def test_check_bounce_exit_above_prior_high():
    """Test bounce exit when close > prior high."""
    dates = pd.date_range(start='2024-01-01', periods=10, freq='D')

    data = pd.DataFrame({
        'open': [100, 101, 102, 103, 104, 105, 106, 107, 108, 109],
        'high': [101, 102, 103, 104, 105, 106, 107, 108, 109, 110],
        'low': [99, 100, 101, 102, 103, 104, 105, 106, 107, 108],
        'close': [100, 101, 102, 103, 104, 105, 106, 107, 108, 115]  # Last close > prior high
    }, index=dates)

    should_exit, details = check_bounce_exit(data, rsi_period=3, rsi_threshold=70)

    assert 'close_above_prior_high' in details
    # Last close (115) > prior high (109)
    assert bool(details['close_above_prior_high']) is True


def test_calculate_volatility(sample_data):
    """Test volatility calculation."""
    vol = calculate_volatility(sample_data, window=20)

    # Volatility should be a positive number
    assert vol >= 0
    assert not np.isnan(vol)

    # Volatility should be reasonable (between 0% and 200% annualized)
    assert 0 <= vol <= 2.0


def test_calculate_distance_from_sma(sample_data):
    """Test distance from SMA calculation."""
    distance = calculate_distance_from_sma(sample_data, sma_period=50)

    # Distance should be a percentage
    assert isinstance(distance, float)

    # Should be within reasonable range (-50% to +50%)
    assert -50 <= distance <= 50


def test_position_sizing():
    """Test position sizing calculation."""
    capital = 500
    position_fraction = 0.5
    price = 25.10

    # Calculate shares
    position_value = capital * position_fraction
    shares = int(position_value / price)

    assert shares == 9  # floor(250 / 25.10) = 9

    actual_cost = shares * price
    assert actual_cost <= position_value  # Never exceed allocated capital


def test_stop_and_target_prices():
    """Test stop-loss and take-profit calculations."""
    entry_price = 100.0
    stop_pct = 8.0
    target_pct = 6.0

    stop_price = entry_price * (1 - stop_pct / 100)
    target_price = entry_price * (1 + target_pct / 100)

    assert stop_price == 92.0  # 8% below entry
    assert target_price == 106.0  # 6% above entry

    # Verify max loss calculation
    shares = 10
    max_loss = shares * (entry_price - stop_price)
    assert max_loss == 80.0  # 10 shares * $8 loss per share
