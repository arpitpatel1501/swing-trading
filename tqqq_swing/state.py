"""State management for tracking positions and signals."""

import json
import pandas as pd
from pathlib import Path
from datetime import datetime
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class StateManager:
    """Manage trading state including open positions, signals, and logs."""

    def __init__(self, state_dir: str = "state"):
        """
        Initialize state manager.

        Args:
            state_dir: Directory to store state files
        """
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)

        self.state_file = self.state_dir / "state.json"
        self.signal_log_file = self.state_dir / "signal_log.csv"

        self.state = self._load_state()
        self.signal_log = self._load_signal_log()

    def _load_state(self) -> Dict[str, Any]:
        """Load state from JSON file."""
        if not self.state_file.exists():
            return self._create_default_state()

        try:
            with open(self.state_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading state: {e}")
            return self._create_default_state()

    def _create_default_state(self) -> Dict[str, Any]:
        """Create default state structure."""
        return {
            'last_update': datetime.now().isoformat(),
            'positions': {},
            'last_signal': {},
            'last_alert_time': {},
            'data_failure_count': {}
        }

    def _load_signal_log(self) -> pd.DataFrame:
        """Load signal log from CSV file."""
        if not self.signal_log_file.exists():
            return pd.DataFrame(columns=[
                'timestamp', 'ticker', 'signal', 'confidence',
                'exit_signal', 'exit_date', 'pnl_pct', 'outcome'
            ])

        try:
            return pd.read_csv(self.signal_log_file)
        except Exception as e:
            logger.error(f"Error loading signal log: {e}")
            return pd.DataFrame()

    def _save_state(self):
        """Save state to JSON file."""
        self.state['last_update'] = datetime.now().isoformat()

        try:
            with open(self.state_file, 'w') as f:
                json.dump(self.state, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error saving state: {e}")

    def _save_signal_log(self):
        """Save signal log to CSV file."""
        try:
            self.signal_log.to_csv(self.signal_log_file, index=False)
        except Exception as e:
            logger.error(f"Error saving signal log: {e}")

    # Position management
    def get_position(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Get current position for a ticker."""
        return self.state.get('positions', {}).get(ticker)

    def set_position(self, ticker: str, position: Dict[str, Any]):
        """Set position for a ticker."""
        if 'positions' not in self.state:
            self.state['positions'] = {}
        self.state['positions'][ticker] = position
        self._save_state()

    def clear_position(self, ticker: str):
        """Clear position for a ticker."""
        if 'positions' in self.state and ticker in self.state['positions']:
            del self.state['positions'][ticker]
            self._save_state()

    def get_open_positions(self) -> Dict[str, Any]:
        """Get all open positions."""
        return self.state.get('positions', {})

    # Signal management
    def get_last_signal(self, ticker: str) -> Optional[str]:
        """Get last signal for a ticker."""
        return self.state.get('last_signal', {}).get(ticker)

    def set_last_signal(self, ticker: str, signal: str):
        """Set last signal for a ticker."""
        if 'last_signal' not in self.state:
            self.state['last_signal'] = {}
        self.state['last_signal'][ticker] = signal
        self._save_state()

    def get_last_alert_time(self, ticker: str) -> Optional[str]:
        """Get last alert time for a ticker."""
        return self.state.get('last_alert_time', {}).get(ticker)

    def set_last_alert_time(self, ticker: str, timestamp: str):
        """Set last alert time for a ticker."""
        if 'last_alert_time' not in self.state:
            self.state['last_alert_time'] = {}
        self.state['last_alert_time'][ticker] = timestamp
        self._save_state()

    # Data failure tracking
    def increment_data_failure(self, ticker: str) -> int:
        """Increment data failure count for a ticker."""
        if 'data_failure_count' not in self.state:
            self.state['data_failure_count'] = {}

        count = self.state['data_failure_count'].get(ticker, 0) + 1
        self.state['data_failure_count'][ticker] = count
        self._save_state()

        return count

    def reset_data_failure(self, ticker: str):
        """Reset data failure count for a ticker."""
        if 'data_failure_count' in self.state and ticker in self.state['data_failure_count']:
            del self.state['data_failure_count'][ticker]
            self._save_state()

    def get_data_failure_count(self, ticker: str) -> int:
        """Get data failure count for a ticker."""
        return self.state.get('data_failure_count', {}).get(ticker, 0)

    # Signal logging (paper trading log)
    def log_signal(self, signal: Dict[str, Any], outcome: str = "OPEN"):
        """
        Log a signal to the signal log.

        Args:
            signal: Signal dictionary
            outcome: Current outcome state (OPEN, CLOSED, etc.)
        """
        ticker = signal.get('ticker', 'UNKNOWN')
        new_row = {
            'timestamp': datetime.now().isoformat(),
            'ticker': ticker,
            'signal': signal.get('signal', 'UNKNOWN'),
            'confidence': signal.get('confidence', 0),
            'exit_signal': '',
            'exit_date': '',
            'pnl_pct': '',
            'outcome': outcome
        }

        self.signal_log = pd.concat(
            [self.signal_log, pd.DataFrame([new_row])],
            ignore_index=True
        )
        self._save_signal_log()

    def update_signal_outcome(self, ticker: str, exit_signal: str,
                             exit_date: str, pnl_pct: float):
        """
        Update a signal's outcome when closed.

        Args:
            ticker: Ticker symbol
            exit_signal: Exit signal type
            exit_date: Exit date
            pnl_pct: P&L percentage
        """
        # Find and update the row
        mask = (self.signal_log['ticker'] == ticker) & \
               (self.signal_log['outcome'] == 'OPEN')

        if mask.any():
            idx = self.signal_log[mask].index[-1]
            self.signal_log.loc[idx, 'exit_signal'] = exit_signal
            self.signal_log.loc[idx, 'exit_date'] = exit_date
            self.signal_log.loc[idx, 'pnl_pct'] = pnl_pct
            self.signal_log.loc[idx, 'outcome'] = 'CLOSED'
            self._save_signal_log()

    # Check if state has changed
    def has_changed(self, original_state: Dict[str, Any]) -> bool:
        """Check if state has changed from original."""
        return self.state != original_state
