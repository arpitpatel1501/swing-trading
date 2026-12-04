"""Tests for watchlist and configuration."""

import pytest
from pathlib import Path
import tempfile
import yaml
from tqqq_swing.watchlist import Watchlist
from tqqq_swing.config import Config


def test_watchlist_loading():
    """Test loading watchlist from file."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write("# Comment line\n")
        f.write("TQQQ.TO\n")
        f.write("\n")  # Empty line
        f.write("SPY\n")
        watchlist_path = f.name

    try:
        watchlist = Watchlist(watchlist_path=watchlist_path, tickers_path="nonexistent.yaml")

        assert len(watchlist) == 2
        assert "TQQQ.TO" in watchlist.tickers
        assert "SPY" in watchlist.tickers

    finally:
        Path(watchlist_path).unlink()


def test_ticker_mapping():
    """Test ticker-to-underlying mapping."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write("TQQQ.TO\n")
        watchlist_path = f.name

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump({"TQQQ.TO": "QQQ"}, f)
        tickers_path = f.name

    try:
        watchlist = Watchlist(watchlist_path=watchlist_path, tickers_path=tickers_path)

        # TQQQ.TO should map to QQQ
        assert watchlist.get_underlying("TQQQ.TO") == "QQQ"

        # Unmapped ticker should return itself
        assert watchlist.get_underlying("SPY") == "SPY"

    finally:
        Path(watchlist_path).unlink()
        Path(tickers_path).unlink()


def test_config_loading():
    """Test configuration loading."""
    config_data = {
        'capital': 500,
        'position_fraction': 0.5,
        'max_open_positions': 1,
        'target_pct': 6,
        'stop_pct': 8,
        'max_hold_days': 5,
        'commission_per_trade': 5.0,
        'slippage_pct': 0.1,
        'no_entry_first_minutes': 15,
        'sma_short': 50,
        'sma_long': 200,
        'rsi_period': 3,
        'rsi_oversold': 20,
        'rsi_overbought': 70,
        'pullback_down_days': 2,
        'ml_probability_threshold': 0.55,
        'ml_training_horizon_days': 2,
        'ml_model_max_age_days': 30,
        'ml_train_min_history_days': 730,
        'news_veto_confidence_threshold': 0.6,
        'news_lookback_hours': 24,
        'alert_heartbeat_hour': 15,
        'alert_telegram_enabled': True,
        'alert_ntfy_enabled': False,
        'data_cache_days': 90
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(config_data, f)
        config_path = f.name

    try:
        config = Config(config_path=config_path)

        assert config.capital == 500
        assert config.position_fraction == 0.5
        assert config.max_open_positions == 1
        assert config.target_pct == 6
        assert config.stop_pct == 8
        assert config.max_hold_days == 5
        assert config.commission_per_trade == 5.0
        assert config.slippage_pct == 0.1
        assert config.no_entry_first_minutes == 15
        assert config.sma_short == 50
        assert config.sma_long == 200
        assert config.rsi_period == 3
        assert config.ml_probability_threshold == 0.55
        assert config.alert_telegram_enabled is True
        assert config.alert_ntfy_enabled is False

    finally:
        Path(config_path).unlink()


def test_config_dict_access():
    """Test dict-like access to config."""
    config_data = {'capital': 500, 'custom_key': 'value'}

    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(config_data, f)
        config_path = f.name

    try:
        config = Config(config_path=config_path)

        assert config['capital'] == 500
        assert config.get('custom_key') == 'value'
        assert config.get('nonexistent', 'default') == 'default'

    finally:
        Path(config_path).unlink()
