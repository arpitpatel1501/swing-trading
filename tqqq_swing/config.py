"""Configuration loader for the trading system."""

import yaml
from pathlib import Path
from typing import Dict, Any


class Config:
    """Load and provide access to configuration settings."""

    def __init__(self, config_path: str = "config.yaml"):
        """
        Load configuration from YAML file.

        Args:
            config_path: Path to config.yaml file
        """
        self.config_path = Path(config_path)
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        with open(self.config_path, 'r') as f:
            self._config: Dict[str, Any] = yaml.safe_load(f)

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value by key."""
        return self._config.get(key, default)

    def __getitem__(self, key: str) -> Any:
        """Allow dict-like access to config values."""
        return self._config[key]

    @property
    def capital(self) -> float:
        """Total capital available for trading (CAD)."""
        return float(self._config['capital'])

    @property
    def position_fraction(self) -> float:
        """Fraction of capital to use per trade."""
        return float(self._config['position_fraction'])

    @property
    def max_open_positions(self) -> int:
        """Maximum number of concurrent positions."""
        return int(self._config['max_open_positions'])

    @property
    def target_pct(self) -> float:
        """Take-profit percentage."""
        return float(self._config['target_pct'])

    @property
    def stop_pct(self) -> float:
        """Stop-loss percentage."""
        return float(self._config['stop_pct'])

    @property
    def max_hold_days(self) -> int:
        """Maximum days to hold a position."""
        return int(self._config['max_hold_days'])

    @property
    def commission_per_trade(self) -> float:
        """Commission charged per trade (CAD)."""
        return float(self._config['commission_per_trade'])

    @property
    def slippage_pct(self) -> float:
        """Expected slippage percentage."""
        return float(self._config['slippage_pct'])

    @property
    def no_entry_first_minutes(self) -> int:
        """Minutes after open to wait before entries."""
        return int(self._config['no_entry_first_minutes'])

    @property
    def sma_short(self) -> int:
        """Short-term SMA period."""
        return int(self._config['sma_short'])

    @property
    def sma_long(self) -> int:
        """Long-term SMA period."""
        return int(self._config['sma_long'])

    @property
    def rsi_period(self) -> int:
        """RSI calculation period."""
        return int(self._config['rsi_period'])

    @property
    def rsi_oversold(self) -> float:
        """RSI oversold threshold."""
        return float(self._config['rsi_oversold'])

    @property
    def rsi_overbought(self) -> float:
        """RSI overbought threshold."""
        return float(self._config['rsi_overbought'])

    @property
    def pullback_down_days(self) -> int:
        """Number of consecutive down days for pullback."""
        return int(self._config['pullback_down_days'])

    @property
    def ml_probability_threshold(self) -> float:
        """Minimum ML probability for entry."""
        return float(self._config['ml_probability_threshold'])

    @property
    def ml_training_horizon_days(self) -> int:
        """ML prediction horizon in days."""
        return int(self._config['ml_training_horizon_days'])

    @property
    def ml_model_max_age_days(self) -> int:
        """Maximum age of ML model before warning."""
        return int(self._config['ml_model_max_age_days'])

    @property
    def ml_train_min_history_days(self) -> int:
        """Minimum history required for training."""
        return int(self._config['ml_train_min_history_days'])

    @property
    def news_veto_confidence_threshold(self) -> float:
        """Confidence threshold for news veto."""
        return float(self._config['news_veto_confidence_threshold'])

    @property
    def news_lookback_hours(self) -> int:
        """Hours of news to fetch."""
        return int(self._config['news_lookback_hours'])

    @property
    def alert_heartbeat_hour(self) -> int:
        """Hour for daily summary (America/Toronto)."""
        return int(self._config['alert_heartbeat_hour'])

    @property
    def alert_telegram_enabled(self) -> bool:
        """Whether Telegram alerts are enabled."""
        return bool(self._config['alert_telegram_enabled'])

    @property
    def alert_ntfy_enabled(self) -> bool:
        """Whether ntfy.sh alerts are enabled."""
        return bool(self._config['alert_ntfy_enabled'])

    @property
    def data_cache_days(self) -> int:
        """Days of cached data to keep."""
        return int(self._config['data_cache_days'])
