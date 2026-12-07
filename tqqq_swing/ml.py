"""Machine learning model for trade probability prediction."""

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, precision_score, confusion_matrix
from sklearn.calibration import calibration_curve
from datetime import datetime, timedelta
from pathlib import Path
import pickle
import json
import logging
from typing import Dict, Any, Tuple, Optional
from .indicators import (
    calculate_sma, calculate_rsi, calculate_volatility,
    calculate_distance_from_sma
)

logger = logging.getLogger(__name__)


class MLModel:
    """Gradient boosting model for predicting bullish probability."""

    def __init__(self, config, model_dir: str = "models"):
        """
        Initialize ML model.

        Args:
            config: Configuration object
            model_dir: Directory to save/load models
        """
        self.config = config
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)

        self.model = None
        self.metadata = {}

    def build_features(self, data: pd.DataFrame, vix_data: Optional[pd.DataFrame] = None,
                   cross_asset_data: Optional[Dict[str, pd.DataFrame]] = None) -> pd.DataFrame:
        """
        Build features for ML model from price data, including cross-asset indicators.

        Features include:
        - Returns over 1/3/5 days
        - Realized volatility (20-day)
        - Distance from 20/50-day SMA
        - RSI(14)
        - VIX level and change
        - Cross-asset features: TNX (10Y yield), DXY (Dollar Index), VIX term structure
        - Day of week (encoded)

        Args:
            data: Daily OHLCV data for the underlying
            vix_data: Daily VIX data (optional)
            cross_asset_data: Dict with 'tnx', 'dx', 'vix3m' DataFrames keyed by symbol

        Returns:
            DataFrame with features
        """
        if len(data) < 50:  # Need enough data for indicators
            raise ValueError(f"Insufficient data: {len(data)} bars, need at least 50")

        df = data.copy()
        features = pd.DataFrame(index=df.index)

        # 1. Returns over different horizons
        features['return_1d'] = df['close'].pct_change(1)
        features['return_3d'] = df['close'].pct_change(3)
        features['return_5d'] = df['close'].pct_change(5)

        # 2. Realized volatility
        features['volatility_20d'] = df['close'].pct_change().rolling(20).std() * np.sqrt(252)

        # 3. Distance from SMAs (as percentage)
        features['distance_20sma'] = calculate_distance_from_sma(df, 20)
        features['distance_50sma'] = calculate_distance_from_sma(df, 50)

        # 4. RSI
        rsi = calculate_rsi(df, period=14)
        features['rsi_14'] = rsi

        # 5. VIX features (if available)
        if vix_data is not None and len(vix_data) > 0:
            # Align VIX dates with our data, handling timezone differences
            # Convert VIX index to match data's timezone if needed
            if vix_data.index.tz is not None and data.index.tz is not None:
                # Both have tz - convert to UTC then align
                vix_aligned = vix_data.tz_convert(None).reindex(df.index.tz_convert(None))
            elif vix_data.index.tz is not None:
                # VIX has tz, data doesn't - strip VIX tz
                vix_aligned = vix_data.tz_convert(None).reindex(df.index)
            elif data.index.tz is not None:
                # Data has tz, VIX doesn't - strip data tz
                vix_aligned = vix_data.reindex(df.index.tz_convert(None))
            else:
                # Neither has tz
                vix_aligned = vix_data.reindex(df.index)

            # Forward-fill missing values to avoid all rows being dropped
            if len(vix_aligned) > 0:
                vix_aligned = vix_aligned.ffill()

            # Compute VIX features with fill_method=None to avoid FutureWarning
            features['vix'] = vix_aligned['close']
            features['vix_change_1d'] = vix_aligned['close'].pct_change(fill_method=None)

        # 6. Cross-asset features (if enabled)
        if self.config.ml_use_cross_asset_features and cross_asset_data is not None:
            # Align each cross-asset column to the base data's index,
            # forward-filling missing values (cross assets may start later)
            def align_series(series: pd.Series) -> pd.Series:
                if not isinstance(series, pd.Series):
                    series = series.iloc[:, 0]
                # Reindex, forward-fill, and fill initial NaNs with 0 to maintain history
                return series.reindex(df.index).ffill().fillna(0)

            # TNX: 10-Year Treasury Yield (proxy for interest rates)
            if 'tnx' in cross_asset_data and cross_asset_data['tnx'] is not None:
                tnx = cross_asset_data['tnx']
                features['tnx_level'] = align_series(tnx['close'] if 'close' in tnx.columns else tnx.iloc[:, 0])
                features['tnx_change_1d'] = align_series(tnx['close'].pct_change(1) if 'close' in tnx.columns else tnx.pct_change(1))

            # DXY: US Dollar Index (proxy for currency effects)
            if 'dx' in cross_asset_data and cross_asset_data['dx'] is not None:
                dx = cross_asset_data['dx']
                features['dx_level'] = align_series(dx['close'] if 'close' in dx.columns else dx.iloc[:, 0])

            # VIX3M: 3-month VIX term structure
            if 'vix3m' in cross_asset_data and cross_asset_data['vix3m'] is not None:
                vix3m = cross_asset_data['vix3m']
                features['vix3m_level'] = align_series(vix3m['close'] if 'close' in vix3m.columns else vix3m.iloc[:, 0])
                features['vix3m_change_1d'] = align_series(vix3m['close'].pct_change(1) if 'close' in vix3m.columns else vix3m.pct_change(1))

        # 7. Temporal features
        features['day_of_week'] = df.index.dayofweek
        features['month'] = df.index.month

        # Drop only initial rows needed for indicators (first 50)
        features = features.iloc[50:]

        # Ensure no NaN rows remain in the training set
        features = features.fillna(0)

        return features

    def create_target(self, data: pd.DataFrame, horizon_days: int = 2) -> pd.Series:
        """
        Create target variable for supervised learning.

        Target is 1 if underlying is up over next N days, 0 otherwise.

        Args:
            data: Daily OHLCV data
            horizon_days: Prediction horizon

        Returns:
            Series with target values (0 or 1)
        """
        # Calculate future returns
        future_close = data['close'].shift(-horizon_days)
        future_return = (future_close / data['close'] - 1) * 100

        # Target: 1 if up > 0%, 0 otherwise
        target = (future_return > 0).astype(int)

        # Remove NaN values (at the end where we don't have future prices)
        target = target[~target.isna()]

        return target

    def train_walk_forward(self, features: pd.DataFrame, target: pd.Series,
                          train_months: int = 12, test_months: int = 3):
        """
        Train and evaluate using walk-forward validation.

        This prevents lookahead bias by only using past data to train
        each model.

        Args:
            features: Feature DataFrame
            target: Target Series
            train_months: Months of data to train on
            test_months: Months of data to test on

        Returns:
            Dictionary with out-of-sample predictions and metrics
        """
        # Align features and target
        common_idx = features.index.intersection(target.index)
        features = features.loc[common_idx]
        target = target.loc[common_idx]

        # Sort by date
        features = features.sort_index()
        target = target.sort_index()

        # Define training and testing periods
        dates = features.index.unique().sort_values()
        start_date = dates[0]
        end_date = dates[-1]

        results = {
            'predictions': [],
            'proba': [],
            'dates': [],
            'actual': []
        }

        current_date = start_date + pd.DateOffset(months=train_months)

        while current_date < end_date:
            # Define train and test windows
            train_end = current_date - pd.DateOffset(days=1)
            test_start = current_date
            test_end = min(current_date + pd.DateOffset(months=test_months), end_date)

            # Split data
            train_mask = features.index <= train_end
            test_mask = (features.index >= test_start) & (features.index <= test_end)

            X_train = features[train_mask]
            y_train = target[train_mask]
            X_test = features[test_mask]
            y_test = target[test_mask]

            if len(X_train) > 0 and len(X_test) > 0:
                # Train model
                model = GradientBoostingClassifier(
                    n_estimators=100,
                    learning_rate=0.1,
                    max_depth=3,
                    random_state=42,
                    subsample=0.8
                )

                model.fit(X_train, y_train)

                # Predict on test set
                y_pred = model.predict(X_test)
                y_proba = model.predict_proba(X_test)[:, 1]

                # Store results
                results['predictions'].extend(y_pred)
                results['proba'].extend(y_proba)
                results['dates'].extend(X_test.index)
                results['actual'].extend(y_test)

                logger.info(
                    f"Trained on {len(X_train)} samples, tested on {len(X_test)} "
                    f"({test_start.date()} to {test_end.date()})"
                )

            # Move forward by test period
            current_date = test_end + pd.DateOffset(days=1)

        # Calculate overall metrics
        if len(results['actual']) > 0:
            metrics = self._calculate_metrics(
                np.array(results['actual']),
                np.array(results['predictions']),
                np.array(results['proba'])
            )
            results.update(metrics)

        return results

    def _calculate_metrics(self, y_true, y_pred, y_proba) -> Dict[str, Any]:
        """Calculate model performance metrics."""
        metrics = {}

        metrics['accuracy'] = accuracy_score(y_true, y_pred)
        metrics['precision'] = precision_score(y_true, y_pred, zero_division=0)

        # Confusion matrix
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
        metrics['confusion_matrix'] = {
            'true_negatives': int(tn),
            'false_positives': int(fp),
            'false_negatives': int(fn),
            'true_positives': int(tp)
        }

        # Win rate (precision)
        metrics['win_rate'] = tp / (tp + fp) if (tp + fp) > 0 else 0

        # Calibration curve (10 bins)
        prob_true, prob_pred = calibration_curve(y_true, y_proba, n_bins=10)
        metrics['calibration'] = {
            'prob_true': prob_true.tolist(),
            'prob_pred': prob_pred.tolist()
        }

        # Brier score
        metrics['brier_score'] = np.mean((y_proba - y_true) ** 2)

        return metrics

    def train_and_save(self, underlying_data: pd.DataFrame,
                       vix_data: Optional[pd.DataFrame] = None,
                       cross_asset_data: Optional[Dict[str, pd.DataFrame]] = None) -> bool:
        """
        Train model and save to disk.

        Args:
            underlying_data: Daily data for the underlying (e.g., QQQ)
            vix_data: Daily VIX data
            cross_asset_data: Dict with 'tnx', 'dx', 'vix3m' DataFrames keyed by symbol

        Returns:
            True if successful, False otherwise
        """
        try:
            # Build features and target
            logger.info("Building features...")
            features = self.build_features(underlying_data, vix_data, cross_asset_data)
            target = self.create_target(underlying_data, self.config.ml_training_horizon_days)

            # Align features and target (both have NaN rows removed but need same indices)
            common_idx = features.index.intersection(target.index)
            features = features.loc[common_idx].sort_index()
            target = target.loc[common_idx].sort_index()

            logger.info(f"Aligned features and target: {len(features)} samples")

            # Train with walk-forward validation
            logger.info("Training with walk-forward validation...")
            results = self.train_walk_forward(
                features, target,
                train_months=12,
                test_months=3
            )

            # Train final model on all available data
            logger.info("Training final model on all data...")
            self.model = GradientBoostingClassifier(
                n_estimators=100,
                learning_rate=0.1,
                max_depth=3,
                random_state=42,
                subsample=0.8
            )

            # Use data after initial window for final model
            min_samples = 252  # 1 year of trading days
            if len(features) > min_samples:
                X_train = features.iloc[min_samples:]
                y_train = target.iloc[min_samples:]
            else:
                X_train = features
                y_train = target

            logger.info(f"Training final model on {len(X_train)} samples")
            self.model.fit(X_train, y_train)

            # Save model and metadata
            model_path = self.model_dir / f"model_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pkl"
            metadata_path = self.model_dir / f"model_metadata_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

            # Save model
            with open(model_path, 'wb') as f:
                pickle.dump(self.model, f)

            # Create and save metadata
            self.metadata = {
                'training_date': datetime.now().isoformat(),
                'data_start_date': underlying_data.index[0].isoformat(),
                'data_end_date': underlying_data.index[-1].isoformat(),
                'feature_count': features.shape[1],
                'training_samples': len(X_train),
                'horizon_days': self.config.ml_training_horizon_days,
                'out_of_sample_metrics': {
                    'accuracy': results.get('accuracy', 0),
                    'precision': results.get('precision', 0),
                    'win_rate': results.get('win_rate', 0),
                    'brier_score': results.get('brier_score', 0),
                    'confusion_matrix': results.get('confusion_matrix', {})
                },
                'features_used': list(features.columns)
            }

            with open(metadata_path, 'w') as f:
                json.dump(self.metadata, f, indent=2, default=str)

            logger.info(f"Model saved to {model_path}")
            logger.info(f"Out-of-sample accuracy: {results.get('accuracy', 0):.3f}")

            return True

        except Exception as e:
            logger.error(f"Error training model: {e}")
            return False

    def load_latest_model(self) -> bool:
        """
        Load the most recent model from disk.

        Returns:
            True if successful, False otherwise
        """
        try:
            # Find latest model file
            model_files = list(self.model_dir.glob("model_*.pkl"))
            if not model_files:
                logger.warning("No model files found")
                return False

            latest_model = max(model_files, key=lambda x: x.stat().st_mtime)

            # Find corresponding metadata
            metadata_pattern = latest_model.stem.replace('model_', 'model_metadata_') + '.json'
            metadata_files = list(self.model_dir.glob(metadata_pattern))

            # Load model
            with open(latest_model, 'rb') as f:
                self.model = pickle.load(f)

            # Load metadata if available
            if metadata_files:
                with open(metadata_files[0], 'r') as f:
                    self.metadata = json.load(f)

            logger.info(f"Loaded model from {latest_model}")
            return True

        except Exception as e:
            logger.error(f"Error loading model: {e}")
            return False

    def predict_probability(self, features: pd.DataFrame) -> Optional[float]:
        """
        Predict bullish probability for current features.

        Args:
            features: Feature DataFrame (should have one row)

        Returns:
            Probability (0-1) or None if prediction fails
        """
        if self.model is None:
            logger.error("No model loaded")
            return None

        try:
            # Ensure we have the same features as training
            expected_features = self.metadata.get('features_used', [])
            if not expected_features:
                logger.error("No feature metadata found")
                return None

            available_features = set(features.columns)
            expected_features_set = set(expected_features)

            if not expected_features_set.issubset(available_features):
                logger.warning(f"Missing features: {expected_features_set - available_features}")
                return None

            # Select and order features EXACTLY as they were during training
            X = features[expected_features]

            # Predict
            proba = self.model.predict_proba(X)[0, 1]

            return float(proba)

        except Exception as e:
            logger.error(f"Error predicting probability: {e}")
            return None

    def is_model_stale(self, max_age_days: int = 30) -> bool:
        """
        Check if model is older than threshold.

        Args:
            max_age_days: Maximum acceptable age in days

        Returns:
            True if model is stale, False otherwise
        """
        if not self.metadata or 'training_date' not in self.metadata:
            return True

        try:
            training_date = datetime.fromisoformat(self.metadata['training_date'])
            age_days = (datetime.now() - training_date).days

            return age_days > max_age_days

        except Exception as e:
            logger.error(f"Error checking model age: {e}")
            return True
