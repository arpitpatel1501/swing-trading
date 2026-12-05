"""Data fetching and caching using yfinance."""

import yfinance as yf
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class DataFetcher:
    """Fetch and cache market data using yfinance."""

    def __init__(self, cache_dir: str = "state/cache"):
        """
        Initialize data fetcher with caching.

        Args:
            cache_dir: Directory to store cached data
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_daily_data(self, ticker: str, period: str = "2y") -> Optional[pd.DataFrame]:
        """
        Fetch daily OHLCV data for a ticker.

        Args:
            ticker: Ticker symbol
            period: Period to fetch (e.g., "2y", "5y", "max")

        Returns:
            DataFrame with OHLCV data, or None if fetch fails
        """
        try:
            # Try to load from cache first (using CSV for compatibility)
            cache_file = self.cache_dir / f"{ticker}_daily.csv"
            cached_data = self._load_cache(cache_file)

            if cached_data is not None and len(cached_data) > 0:
                # Check if cache is recent enough (within last day)
                last_date = cached_data.index[-1]
                if isinstance(last_date, pd.Timestamp):
                    now = pd.Timestamp.now(tz=last_date.tz) if last_date.tzinfo is not None else pd.Timestamp.now()
                    days_old = (now - last_date).days
                    if days_old < 2:  # Cache is fresh
                        logger.debug(f"Using cached data for {ticker}")
                        return cached_data

            # Fetch fresh data
            logger.info(f"Fetching daily data for {ticker}")
            ticker_obj = yf.Ticker(ticker)
            data = ticker_obj.history(period=period, interval="1d")

            if data is None or len(data) == 0:
                logger.error(f"No data returned for {ticker}")
                return None

            # Clean up column names (yfinance returns capitalized names)
            data.columns = [col.lower() for col in data.columns]

            # Save to cache (CSV format for better compatibility)
            self._save_cache(cache_file, data)

            return data

        except Exception as e:
            logger.error(f"Error fetching daily data for {ticker}: {e}")
            return None

    def get_intraday_data(self, ticker: str, period: str = "5d") -> Optional[pd.DataFrame]:
        """
        Fetch intraday (30-minute) data for recent analysis.

        Args:
            ticker: Ticker symbol
            period: Period to fetch (e.g., "1d", "5d")

        Returns:
            DataFrame with 30-minute OHLCV data, or None if fetch fails
        """
        try:
            logger.info(f"Fetching intraday data for {ticker}")
            ticker_obj = yf.Ticker(ticker)
            data = ticker_obj.history(period=period, interval="30m")

            if data is None or len(data) == 0:
                logger.warning(f"No intraday data returned for {ticker}")
                return None

            # Clean up column names
            data.columns = [col.lower() for col in data.columns]

            return data

        except Exception as e:
            logger.error(f"Error fetching intraday data for {ticker}: {e}")
            return None

    def get_latest_price(self, ticker: str) -> Tuple[Optional[float], Optional[datetime]]:
        """
        Get the most recent price and timestamp.

        Args:
            ticker: Ticker symbol

        Returns:
            Tuple of (price, timestamp), or (None, None) if unavailable
        """
        try:
            # Try intraday data first for most recent price
            intraday = self.get_intraday_data(ticker, period="1d")
            if intraday is not None and len(intraday) > 0:
                latest_bar = intraday.iloc[-1]
                latest_time = intraday.index[-1]
                return float(latest_bar['close']), latest_time.to_pydatetime()

            # Fall back to daily data
            daily = self.get_daily_data(ticker, period="5d")
            if daily is not None and len(daily) > 0:
                latest_bar = daily.iloc[-1]
                latest_time = daily.index[-1]
                return float(latest_bar['close']), latest_time.to_pydatetime()

            return None, None

        except Exception as e:
            logger.error(f"Error getting latest price for {ticker}: {e}")
            return None, None

    def check_data_freshness(self, ticker: str, max_age_minutes: int = 30) -> bool:
        """
        Check if data is fresh enough for trading decisions.

        Args:
            ticker: Ticker symbol
            max_age_minutes: Maximum age in minutes to consider fresh

        Returns:
            True if data is fresh, False otherwise
        """
        price, timestamp = self.get_latest_price(ticker)

        if price is None or timestamp is None:
            return False

        # Fix timezone issue: use timestamp's timezone info for comparison
        age_minutes = (datetime.now(timestamp.tzinfo) - timestamp).total_seconds() / 60

        if age_minutes > max_age_minutes:
            logger.warning(
                f"Data for {ticker} is {age_minutes:.1f} minutes old "
                f"(last: {timestamp})"
            )
            return False

        return True

    def _load_cache(self, cache_file: Path) -> Optional[pd.DataFrame]:
        """Load data from cache file if it exists."""
        if not cache_file.exists():
            return None

        try:
            df = pd.read_csv(cache_file, index_col=0)
            # Handle timezone-aware datetime index
            df.index = pd.to_datetime(df.index, utc=True)
            # Lowercase all column names for consistency with yfinance output
            df.columns = [col.lower() for col in df.columns]
            return df
        except Exception as e:
            logger.warning(f"Error loading cache {cache_file}: {e}")
            return None

    def _save_cache(self, cache_file: Path, data: pd.DataFrame):
        """Save data to cache file."""
        try:
            data.to_csv(cache_file)
        except Exception as e:
            logger.warning(f"Error saving cache {cache_file}: {e}")

    def clear_old_cache(self, max_age_days: int = 90):
        """
        Remove cache files older than specified days.

        Args:
            max_age_days: Maximum age in days before deletion
        """
        cutoff = datetime.now() - timedelta(days=max_age_days)

        for cache_file in self.cache_dir.glob("*.csv"):
            try:
                file_time = datetime.fromtimestamp(cache_file.stat().st_mtime)
                if file_time < cutoff:
                    cache_file.unlink()
                    logger.info(f"Removed old cache file: {cache_file.name}")
            except Exception as e:
                logger.warning(f"Error checking cache file {cache_file}: {e}")
