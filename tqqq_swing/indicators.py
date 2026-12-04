"""Technical indicators for trading signals."""

import pandas as pd
import numpy as np
from typing import Tuple


def calculate_sma(data: pd.DataFrame, period: int, column: str = 'close') -> pd.Series:
    """
    Calculate Simple Moving Average.

    Args:
        data: DataFrame with OHLCV data
        period: SMA period
        column: Column to calculate SMA on

    Returns:
        Series with SMA values
    """
    return data[column].rolling(window=period, min_periods=period).mean()


def calculate_rsi(data: pd.DataFrame, period: int = 14, column: str = 'close') -> pd.Series:
    """
    Calculate Relative Strength Index (RSI).

    Args:
        data: DataFrame with OHLCV data
        period: RSI period
        column: Column to calculate RSI on

    Returns:
        Series with RSI values (0-100)
    """
    delta = data[column].diff()

    gain = (delta.where(delta > 0, 0)).rolling(window=period, min_periods=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period, min_periods=period).mean()

    # Avoid division by zero
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    return rsi


def check_regime(data: pd.DataFrame, sma_short: int = 50, sma_long: int = 200) -> Tuple[bool, dict]:
    """
    Check if the market regime allows buying.

    Regime is ON when:
    - Close > 50-day SMA
    - 50-day SMA > 200-day SMA

    Args:
        data: DataFrame with OHLCV data (must have enough history)
        sma_short: Short-term SMA period (default 50)
        sma_long: Long-term SMA period (default 200)

    Returns:
        Tuple of (regime_on: bool, details: dict)
    """
    if len(data) < sma_long:
        return False, {
            'regime_on': False,
            'reason': f'Insufficient data (need {sma_long} bars, have {len(data)})'
        }

    sma_50 = calculate_sma(data, sma_short)
    sma_200 = calculate_sma(data, sma_long)

    latest_close = data['close'].iloc[-1]
    latest_sma_50 = sma_50.iloc[-1]
    latest_sma_200 = sma_200.iloc[-1]

    close_above_50 = latest_close > latest_sma_50
    sma_50_above_200 = latest_sma_50 > latest_sma_200

    regime_on = close_above_50 and sma_50_above_200

    return regime_on, {
        'regime_on': regime_on,
        'close': latest_close,
        'sma_50': latest_sma_50,
        'sma_200': latest_sma_200,
        'close_above_50': close_above_50,
        'sma_50_above_200': sma_50_above_200
    }


def check_pullback(data: pd.DataFrame, rsi_period: int = 3,
                   rsi_threshold: float = 20,
                   down_days: int = 2) -> Tuple[bool, dict]:
    """
    Check for pullback condition (entry trigger).

    Pullback occurs when EITHER:
    - RSI(3) < 20, OR
    - 2+ consecutive down days

    Args:
        data: DataFrame with OHLCV data
        rsi_period: RSI period
        rsi_threshold: RSI oversold threshold
        down_days: Number of consecutive down days required

    Returns:
        Tuple of (is_pullback: bool, details: dict)
    """
    if len(data) < max(rsi_period + 1, down_days + 1):
        return False, {
            'is_pullback': False,
            'reason': 'Insufficient data for pullback check'
        }

    # Calculate RSI
    rsi = calculate_rsi(data, period=rsi_period)
    latest_rsi = rsi.iloc[-1]
    rsi_oversold = latest_rsi < rsi_threshold

    # Check consecutive down days
    closes = data['close'].iloc[-(down_days + 1):]
    consecutive_down = all(closes.iloc[i] > closes.iloc[i + 1]
                          for i in range(len(closes) - 1))

    is_pullback = rsi_oversold or consecutive_down

    return is_pullback, {
        'is_pullback': is_pullback,
        'rsi': latest_rsi,
        'rsi_oversold': rsi_oversold,
        'consecutive_down_days': consecutive_down,
        'down_days_required': down_days
    }


def check_bounce_exit(data: pd.DataFrame, rsi_period: int = 3,
                     rsi_threshold: float = 70) -> Tuple[bool, dict]:
    """
    Check for bounce exit condition.

    Bounce exit occurs when EITHER:
    - RSI(3) > 70, OR
    - Close > prior day's high

    Args:
        data: DataFrame with OHLCV data
        rsi_period: RSI period
        rsi_threshold: RSI overbought threshold

    Returns:
        Tuple of (should_exit: bool, details: dict)
    """
    if len(data) < max(rsi_period + 1, 2):
        return False, {
            'should_exit': False,
            'reason': 'Insufficient data for bounce check'
        }

    # Calculate RSI
    rsi = calculate_rsi(data, period=rsi_period)
    latest_rsi = rsi.iloc[-1]
    rsi_overbought = latest_rsi > rsi_threshold

    # Check if close > prior day's high
    latest_close = data['close'].iloc[-1]
    prior_high = data['high'].iloc[-2]
    close_above_prior_high = latest_close > prior_high

    should_exit = rsi_overbought or close_above_prior_high

    return should_exit, {
        'should_exit': should_exit,
        'rsi': latest_rsi,
        'rsi_overbought': rsi_overbought,
        'latest_close': latest_close,
        'prior_high': prior_high,
        'close_above_prior_high': close_above_prior_high
    }


def calculate_volatility(data: pd.DataFrame, window: int = 20) -> float:
    """
    Calculate realized volatility (annualized standard deviation of returns).

    Args:
        data: DataFrame with OHLCV data
        window: Lookback window for volatility

    Returns:
        Annualized volatility
    """
    returns = data['close'].pct_change()
    volatility = returns.rolling(window=window).std() * np.sqrt(252)
    return volatility.iloc[-1] if len(volatility) > 0 else 0.0


def calculate_distance_from_sma(data: pd.DataFrame, sma_period: int) -> float:
    """
    Calculate percentage distance from SMA.

    Args:
        data: DataFrame with OHLCV data
        sma_period: SMA period

    Returns:
        Percentage distance (positive = above SMA, negative = below)
    """
    sma = calculate_sma(data, sma_period)
    latest_close = data['close'].iloc[-1]
    latest_sma = sma.iloc[-1]

    if pd.isna(latest_sma) or latest_sma == 0:
        return 0.0

    return ((latest_close - latest_sma) / latest_sma) * 100
