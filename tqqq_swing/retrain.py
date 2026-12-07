#!/usr/bin/env python3
"""Retrain ML model and save to models/ directory."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tqqq_swing.config import Config
from tqqq_swing.watchlist import Watchlist
from tqqq_swing.data import DataFetcher
from tqqq_swing.ml import MLModel
from tqqq_swing.alerts import AlertManager
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Retrain ML model for all underlyings in watchlist."""
    config = Config()
    watchlist = Watchlist()
    data_fetcher = DataFetcher()
    alert_manager = AlertManager(config)

    # Get unique underlyings from watchlist
    underlyings = set()
    for ticker in watchlist.tickers:
        underlying = watchlist.get_underlying(ticker)
        underlyings.add(underlying)

    logger.info(f"Retraining models for: {underlyings}")

    success_count = 0

    # Pre-fetch cross-asset data once for all models
    cross_assets = {
        'tnx': '^TNX',
        'dx': 'DX-Y.NYB',
        'vix3m': '^VIX3M'
    }
    cross_asset_data = {}
    for key, ticker_symbol in cross_assets.items():
        data = data_fetcher.get_daily_data(ticker_symbol, period="max")
        if data is not None:
            cross_asset_data[key] = data
            logger.info(f"Loaded cross-asset data for {key}: {len(data)} rows")
        else:
            logger.warning(f"Could not fetch cross-asset data for {key} ({ticker_symbol})")

    for underlying in underlyings:
        try:
            logger.info(f"Fetching data for {underlying}...")
            underlying_data = data_fetcher.get_daily_data(underlying, period="max")

            if underlying_data is None or len(underlying_data) < 252:
                logger.error(f"Insufficient data for {underlying}")
                alert_manager.send_warning(
                    f"⚠️ Retraining failed for {underlying}: insufficient data"
                )
                continue

            # Fetch VIX data
            vix_data = data_fetcher.get_daily_data("^VIX", period="max")

            # Train model
            logger.info(f"Training model for {underlying}...")
            ml_model = MLModel(config)
            success = ml_model.train_and_save(underlying_data, vix_data, cross_asset_data)

            if success:
                success_count += 1
                logger.info(f"✅ Model retrained successfully for {underlying}")
            else:
                logger.error(f"❌ Model retraining failed for {underlying}")
                alert_manager.send_warning(
                    f"⚠️ Retraining failed for {underlying}"
                )

        except Exception as e:
            logger.error(f"Error retraining {underlying}: {e}")
            alert_manager.send_warning(
                f"⚠️ Retraining error for {underlying}: {str(e)[:100]}"
            )

    if success_count > 0:
        logger.info(f"✅ Retraining complete: {success_count}/{len(underlyings)} models")
    else:
        logger.error("❌ All model retraining failed")
        sys.exit(1)


if __name__ == "__main__":
    main()