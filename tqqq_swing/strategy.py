"""Core trading strategy implementation."""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from typing import Dict, Any, Optional, Tuple
from .market_calendar import minutes_since_open, is_market_open
from .indicators import (
    check_regime, check_pullback, check_bounce_exit,
    calculate_distance_from_sma
)

logger = logging.getLogger(__name__)


class TradingStrategy:
    """Implements the swing trading strategy rules."""

    def __init__(self, config, ml_model, news_service=None):
        """
        Initialize trading strategy.

        Args:
            config: Configuration object
            ml_model: ML model for probability prediction
            news_service: News sentiment service (optional)
        """
        self.config = config
        self.ml_model = ml_model
        self.news_service = news_service
        self._cross_asset_data = None

    def set_cross_asset_data(self, cross_asset_data: Dict[str, pd.DataFrame]):
        """Set pre-fetched cross-asset data for consistent feature building."""
        self._cross_asset_data = cross_asset_data

    def analyze_ticker(self, ticker: str, underlying_data: pd.DataFrame,
                      ticker_data: pd.DataFrame,
                      current_price: float) -> Dict[str, Any]:
        """
        Analyze a ticker and return trading signal.

        Args:
            ticker: Ticker symbol (e.g., "TQQQ.TO")
            underlying_data: Daily data for underlying index/ETF
            ticker_data: Daily data for the ticker itself
            current_price: Current price of the ticker

        Returns:
            Dictionary with signal details
        """
        signal = {
            'ticker': ticker,
            'timestamp': datetime.now().isoformat(),
            'current_price': current_price,
            'signal': 'HOLD',
            'confidence': 0.0,
            'details': {},
            'position': None  # For BUY signals only
        }

        # Step 1: Check market regime using underlying
        regime_on, regime_details = check_regime(
            underlying_data,
            sma_short=self.config.sma_short,
            sma_long=self.config.sma_long
        )
        signal['details']['regime'] = regime_details

        if not regime_on:
            signal['signal'] = 'CASH'
            signal['details']['reason'] = 'Regime is OFF'
            return signal

        # Step 2: Check if we're in a pullback
        is_pullback, pullback_details = check_pullback(
            underlying_data,
            rsi_period=self.config.rsi_period,
            rsi_threshold=self.config.rsi_oversold,
            down_days=self.config.pullback_down_days
        )
        signal['details']['pullback'] = pullback_details

        # Step 3: Get ML probability
        ml_probability = self._get_ml_probability(underlying_data)
        signal['details']['ml_probability'] = ml_probability

        # Step 4: Check news sentiment (veto only)
        news_veto = self._check_news_veto()
        signal['details']['news_veto'] = news_veto

        # Step 5: Check if within entry window
        minutes_since_market_open = minutes_since_open()
        if minutes_since_market_open < self.config.no_entry_first_minutes:
            signal['signal'] = 'HOLD'
            signal['details']['reason'] = f'Within first {self.config.no_entry_first_minutes} minutes'
            return signal

        # Step 6: Determine signal
        if (is_pullback and
            ml_probability is not None and
            ml_probability >= self.config.ml_probability_threshold and
            not news_veto.get('veto', False)):

            # BUY signal
            signal['signal'] = 'BUY'
            signal['confidence'] = ml_probability

            # Calculate position details with dynamic sizing
            position = self._calculate_position(ticker, current_price, ml_probability)
            signal['position'] = position

            if position['shares'] == 0:
                signal['signal'] = 'HOLD'
                signal['details']['reason'] = 'Price too high for position sizing'

        else:
            # Check why no BUY
            reasons = []
            if not is_pullback:
                reasons.append('Not in pullback')
            if ml_probability is None:
                reasons.append('ML confidence unavailable')
            elif ml_probability < self.config.ml_probability_threshold:
                reasons.append(f'ML confidence {ml_probability:.2f} < {self.config.ml_probability_threshold}')
            if news_veto.get('veto', False):
                reasons.append('News veto active')

            signal['signal'] = 'HOLD'
            signal['details']['reason'] = ', '.join(reasons)

        return signal

    def check_exit(self, position: Dict[str, Any], underlying_data: pd.DataFrame,
                  ticker_data: pd.DataFrame, current_price: float) -> Dict[str, Any]:
        """
        Check if an open position should be exited.

        Args:
            position: Position details from state
            underlying_data: Daily data for underlying
            ticker_data: Daily data for ticker
            current_price: Current price

        Returns:
            Dictionary with exit decision
        """
        entry_price = position['entry_price']
        entry_date = position['entry_date']
        shares = position['shares']
        max_price_seen = position.get('max_price_seen', current_price)

        # Update max price seen for trailing stop
        max_price_seen = max(max_price_seen, current_price)
        position['max_price_seen'] = max_price_seen

        exit_decision = {
            'should_exit': False,
            'reason': '',
            'exit_price': current_price,
            'pnl_pct': 0.0,
            'pnl_abs': 0.0,
            'details': {}
        }

        # Calculate current P&L
        pnl_pct = (current_price - entry_price) / entry_price * 100
        pnl_abs = (current_price - entry_price) * shares
        exit_decision['pnl_pct'] = pnl_pct
        exit_decision['pnl_abs'] = pnl_abs

        # Exit Condition 1: Take-profit
        if pnl_pct >= self.config.target_pct:
            exit_decision['should_exit'] = True
            exit_decision['reason'] = f'Hit take-profit at {pnl_pct:.1f}%'
            exit_decision['details']['exit_type'] = 'TAKE_PROFIT'
            return exit_decision

        # Exit Condition 2: Trailing Stop-loss
        trailing_stop_pct = self.config.get('trailing_stop_pct', self.config.stop_pct)
        stop_price = max_price_seen * (1 - trailing_stop_pct / 100)

        if current_price <= stop_price:
            exit_decision['should_exit'] = True
            exit_decision['reason'] = f'Hit trailing stop at ${current_price:.2f} (Max seen: ${max_price_seen:.2f})'
            exit_decision['details']['exit_type'] = 'TRAILING_STOP'
            return exit_decision

        # Exit Condition 3: Initial Stop-loss (hard floor)
        initial_stop_price = entry_price * (1 - self.config.stop_pct / 100)
        if current_price <= initial_stop_price:
            exit_decision['should_exit'] = True
            exit_decision['reason'] = f'Hit initial stop-loss at {pnl_pct:.1f}%'
            exit_decision['details']['exit_type'] = 'STOP_LOSS'
            return exit_decision

        # Exit Condition 4: Time stop
        if isinstance(entry_date, str):
            entry_date = datetime.fromisoformat(entry_date)

        trading_days_held = self._count_trading_days(entry_date, datetime.now())

        if trading_days_held >= self.config.max_hold_days:
            exit_decision['should_exit'] = True
            exit_decision['reason'] = f'Held for {trading_days_held} trading days (max: {self.config.max_hold_days})'
            exit_decision['details']['exit_type'] = 'TIME_STOP'
            return exit_decision

        # Exit Condition 5: Regime turned off
        regime_on, regime_details = check_regime(
            underlying_data,
            sma_short=self.config.sma_short,
            sma_long=self.config.sma_long
        )

        if not regime_on:
            exit_decision['should_exit'] = True
            exit_decision['reason'] = 'Regime turned OFF'
            exit_decision['details']['exit_type'] = 'REGIME_CHANGE'
            return exit_decision

        # Exit Condition 6: Bounce exit
        should_bounce_exit, bounce_details = check_bounce_exit(
            underlying_data,
            rsi_period=self.config.rsi_period,
            rsi_threshold=self.config.rsi_overbought
        )

        if should_bounce_exit:
            exit_decision['should_exit'] = True
            exit_decision['reason'] = 'Bounce exit triggered'
            exit_decision['details']['exit_type'] = 'BOUNCE_EXIT'
            exit_decision['details']['bounce'] = bounce_details
            return exit_decision

        return exit_decision

    def _get_ml_probability(self, underlying_data: pd.DataFrame) -> Optional[float]:
        """Get ML probability for the current market state."""
        try:
            # Use pre-fetched cross-asset data if available (for backtesting consistency)
            if self._cross_asset_data is not None:
                cross_asset_data = self._cross_asset_data
            else:
                # Fetch cross-asset data (live trading)
                from .data import DataFetcher
                fetcher = DataFetcher()

                cross_assets = {
                    'tnx': '^TNX',
                    'dxy': 'DX-Y.NYB',
                    'vix': '^VIX',
                    'vix3m': '^VIX3M'
                }

                cross_asset_data = {}
                for key, ticker in cross_assets.items():
                    data = fetcher.get_daily_data(ticker, period="2y")
                    if data is not None:
                        cross_asset_data[key] = data

            # Build features for current data
            features_df = self.ml_model.build_features(underlying_data, cross_asset_data=cross_asset_data)

            if features_df.empty:
                logger.warning("No features generated for ML prediction")
                return None

            # Use most recent features
            current_features = features_df.iloc[-1:].copy()

            # Predict probability
            probability = self.ml_model.predict_probability(current_features)

            return probability

        except Exception as e:
            logger.error(f"Error getting ML probability: {e}")
            return None

    def _check_news_veto(self) -> Dict[str, Any]:
        """Check news sentiment for veto."""
        veto = {
            'veto': False,
            'reason': '',
            'confidence': 0.0,
            'details': {}
        }

        if self.news_service is None:
            return veto

        try:
            sentiment = self.news_service.get_sentiment()

            if sentiment.get('risk') == 'risk_off' and \
               sentiment.get('confidence', 0) > self.config.news_veto_confidence_threshold:
                veto['veto'] = True
                veto['reason'] = sentiment.get('reason', 'Risk-off sentiment')
                veto['confidence'] = sentiment.get('confidence', 0)
                veto['details'] = sentiment

            return veto

        except Exception as e:
            logger.error(f"Error checking news veto: {e}")
            return veto

    def _calculate_position(self, ticker: str, current_price: float, ml_probability: float = 0.5) -> Dict[str, Any]:
        """
        Calculate position details for a BUY signal with dynamic sizing.

        Args:
            ticker: Ticker symbol
            current_price: Current price
            ml_probability: ML confidence probability

        Returns:
            Dictionary with position details
        """
        # Dynamic sizing: Increase position fraction based on confidence (e.g., 0.5 to 1.0 multiplier)
        confidence_multiplier = min(1.0, max(0.5, ml_probability / self.config.ml_probability_threshold))
        adjusted_fraction = self.config.position_fraction * confidence_multiplier

        position_value = self.config.capital * adjusted_fraction

        # Calculate number of shares (round down to whole shares)
        shares = int(position_value / current_price)

        # Calculate target and stop prices
        target_price = current_price * (1 + self.config.target_pct / 100)
        stop_price = current_price * (1 - self.config.stop_pct / 100)

        # Calculate maximum loss
        max_loss = shares * (current_price - stop_price)

        # Calculate commissions
        commission = self.config.commission_per_trade
        total_cost = (shares * current_price) + commission

        # Calculate position as percentage of capital
        position_pct = (total_cost / self.config.capital) * 100

        return {
            'ticker': ticker,
            'entry_price': current_price,
            'target_price': target_price,
            'stop_price': stop_price,
            'shares': shares,
            'position_value': shares * current_price,
            'max_loss': max_loss,
            'commission': commission,
            'total_cost': total_cost,
            'position_pct_of_capital': position_pct,
            'entry_date': datetime.now().isoformat(),
            'max_price_seen': current_price  # For trailing stop
        }

    def _count_trading_days(self, start_date: datetime, end_date: datetime) -> int:
        """Count trading days between two dates."""
        # Simple implementation - counts weekdays, not accounting for holidays
        days = np.busday_count(
            start_date.date(),
            end_date.date()
        )
        return int(days)

    def validate_position_capacity(self, current_positions: list) -> bool:
        """
        Check if we have capacity for a new position.

        Args:
            current_positions: List of open positions

        Returns:
            True if we can open a new position, False otherwise
        """
        if len(current_positions) >= self.config.max_open_positions:
            logger.debug(f"At max open positions ({self.config.max_open_positions})")
            return False

        # Check if we have enough capital for a minimum position
        min_position_value = 10  # Minimum CAD value
        available_capital = self.config.capital * (1 - self.config.position_fraction)

        if available_capital < min_position_value:
            logger.debug(f"Insufficient capital for new position: {available_capital:.2f} CAD")
            return False

        return True
