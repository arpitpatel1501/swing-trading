"""Watchlist and ticker mapping loader."""

import yaml
from pathlib import Path
from typing import List, Dict


class Watchlist:
    """Load and manage the trading watchlist and ticker mappings."""

    def __init__(self, watchlist_path: str = "watchlist.txt",
                 tickers_path: str = "tickers.yaml"):
        """
        Load watchlist and ticker mappings.

        Args:
            watchlist_path: Path to watchlist file (one ticker per line)
            tickers_path: Path to ticker mappings file (ticker: underlying)
        """
        self.watchlist_path = Path(watchlist_path)
        self.tickers_path = Path(tickers_path)

        if not self.watchlist_path.exists():
            raise FileNotFoundError(f"Watchlist not found: {watchlist_path}")

        self._tickers = self._load_watchlist()
        self._mappings = self._load_mappings()

    def _load_watchlist(self) -> List[str]:
        """Load tickers from watchlist file."""
        tickers = []
        with open(self.watchlist_path, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip empty lines and comments
                if line and not line.startswith('#'):
                    tickers.append(line)
        return tickers

    def _load_mappings(self) -> Dict[str, str]:
        """Load ticker-to-underlying mappings."""
        if not self.tickers_path.exists():
            return {}

        with open(self.tickers_path, 'r') as f:
            mappings = yaml.safe_load(f) or {}

        return mappings

    @property
    def tickers(self) -> List[str]:
        """Get list of tickers to analyze."""
        return self._tickers

    def get_underlying(self, ticker: str) -> str:
        """
        Get the underlying ticker for trend analysis.

        For leveraged ETFs, returns the underlying index/ETF.
        For regular tickers, returns the ticker itself.

        Args:
            ticker: The ticker symbol

        Returns:
            Underlying ticker symbol for trend analysis
        """
        return self._mappings.get(ticker, ticker)

    def __len__(self) -> int:
        """Return number of tickers in watchlist."""
        return len(self._tickers)

    def __iter__(self):
        """Allow iteration over tickers."""
        return iter(self._tickers)
