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
        """Base fraction of capital to use per trade."""
        return float(self._config.get('position_fraction', 0.5))

    @property
    def min_position_fraction(self) -> float:
        """Minimum position fraction (at low confidence)."""
        return float(self._config.get('min_position_fraction', 0.2))

    @property
    def max_position_fraction(self) -> float:
        """Maximum position fraction (at high confidence)."""
        return float(self._config.get('max_position_fraction', 0.8))

    @property
    def position_fraction_confidence_slope(self) -> float:
        """How aggressively to scale position with confidence."""
        return float(self._config.get('position_fraction_confidence_slope', 1.5))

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
        return float(self._config.get('slippage_pct', 0.1))

    # Trailing stop settings
    @property
    def trailing_stop_atr_mult(self) -> float:
        """ATR multiplier for trailing stop."""
        return float(self._config.get('trailing_stop_atr_mult', 2.0))

    @property
    def trailing_stop_activation_pct(self) -> float:
        """Activate trailing stop after this % gain."""
        return float(self._config.get('trailing_stop_activation_pct', 2.0))

    # Scaling settings
    @property
    def scale_in_enabled(self) -> bool:
        """Enable scaling into positions."""
        return bool(self._config.get('scale_in_enabled', True))

    @property
    def scale_in_max_parts(self) -> int:
        """Maximum number of scale-in parts."""
        return int(self._config.get('scale_in_max_parts', 3))

    @property
    def scale_in_pullback_pct(self) -> float:
        """Additional pullback % for each scale-in."""
        return float(self._config.get('scale_in_pullback_pct', 1.5))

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
    def ml_use_cross_asset_features(self) -> bool:
        """Enable cross-asset features for ML."""
        return bool(self._config.get('ml_use_cross_asset_features', True))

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

    @property
    def fallback_data_source(self) -> str:
        """Fallback data source ('stooq' or 'alphavantage')."""
        return self._config.get('fallback_data_source', 'stooq')

    @property
    def alphavantage_api_key(self) -> str:
        """Alpha Vantage API key for fallback data."""
        return self._config.get('alphavantage_api_key', '')
