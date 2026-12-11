#!/usr/bin/env python3
"""Backtesting engine for the swing trading strategy."""

import pandas as pd
import numpy as np
import yaml
from pathlib import Path
import json
from datetime import datetime, timedelta
import logging
import matplotlib.pyplot as plt
from typing import Dict, List, Any, Optional, Tuple

from tqqq_swing.config import Config
from tqqq_swing.watchlist import Watchlist
from tqqq_swing.indicators import check_regime
from tqqq_swing.strategy import TradingStrategy
from tqqq_swing.ml import MLModel
from tqqq_swing.data import DataFetcher

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Backtester:
    """Backtest the swing trading strategy over historical data."""

    def __init__(self, config_path: str = "config.yaml",
                 watchlist_path: str = "watchlist.txt",
                 tickers_path: str = "tickers.yaml"):
        """
        Initialize backtester.

        Args:
            config_path: Path to config file
            watchlist_path: Path to watchlist file
            tickers_path: Path to ticker mappings file
        """
        self.config = Config(config_path)
        self.watchlist = Watchlist(watchlist_path, tickers_path)
        self.data_fetcher = DataFetcher()
        self.ml_model = MLModel(self.config)
        self.strategy = TradingStrategy(self.config, self.ml_model)

        # Backtest state
        self.results = {}
        self.trades = []
        self.equity_curve = []

    def backtest_ticker(self, ticker: str, start_date: str = "2020-01-01",
                       end_date: Optional[str] = None) -> Dict[str, Any]:
        """
        Backtest a single ticker over a historical period.

        Args:
            ticker: Ticker symbol
            start_date: Start date for backtest (YYYY-MM-DD)
            end_date: End date for backtest (YYYY-MM-DD, defaults to yesterday)

        Returns:
            Dictionary with backtest results
        """
        if end_date is None:
            end_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        logger.info(f"Backtesting {ticker} from {start_date} to {end_date}")

        # Fetch historical data
        underlying = self.watchlist.get_underlying(ticker)

        logger.info(f"Fetching underlying data for {underlying}...")
        underlying_data = self.data_fetcher.get_daily_data(underlying, period="max")
        ticker_data = self.data_fetcher.get_daily_data(ticker, period="max")

        if underlying_data is None or ticker_data is None:
            logger.error(f"Could not fetch data for {ticker} or {underlying}")
            return {}

        # Filter to backtest period
        mask = (underlying_data.index >= start_date) & (underlying_data.index <= end_date)
        underlying_data = underlying_data[mask]

        mask = (ticker_data.index >= start_date) & (ticker_data.index <= end_date)
        ticker_data = ticker_data[mask]

        if len(underlying_data) < 100:  # Need enough data for indicators
            logger.error(f"Insufficient data for {ticker}: {len(underlying_data)} bars")
            return {}

        # Train ML model on first portion of data
        logger.info("Training ML model on historical data...")
        train_cutoff = int(len(underlying_data) * 0.7)  # Use 70% for training

        train_data = underlying_data.iloc[:train_cutoff]

        # Fetch cross-asset data for training
        cross_assets = {
            'tnx': '^TNX',
            'dx': 'DX-Y.NYB',
            'vix3m': '^VIX3M'
        }
        cross_asset_data = {}
        for key, ticker_symbol in cross_assets.items():
            data = self.data_fetcher.get_daily_data(ticker_symbol, period="max")
            cross_asset_data[key] = data

        self.ml_model.train_and_save(train_data, cross_asset_data=cross_asset_data)

        # Pass the pre-fetched cross-asset data to the strategy for consistent feature building
        self.strategy.set_cross_asset_data(cross_asset_data)

        # Run backtest
        logger.info("Running backtest simulation...")
        trades = self._simulate_trading(underlying_data, ticker_data, ticker)

        # Calculate performance metrics
        metrics = self._calculate_metrics(trades, ticker_data, ticker)

        # Store results INCLUDING price_data for chart generation
        result = {
            'ticker': ticker,
            'underlying': underlying,
            'period': f"{start_date} to {end_date}",
            'trades': trades,
            'metrics': metrics,
            'price_data': ticker_data  # ADD THIS
        }

        self.results[ticker] = result
        return result

    def backtest_all(self, start_date: str = "2020-01-01",
                    end_date: Optional[str] = None) -> Dict[str, Any]:
        """
        Backtest all tickers in the watchlist.

        Args:
            start_date: Start date for backtest
            end_date: End date for backtest

        Returns:
            Dictionary with aggregated results
        """
        all_results = {}

        for ticker in self.watchlist.tickers:
            result = self.backtest_ticker(ticker, start_date, end_date)
            if result:
                all_results[ticker] = result

        # Calculate aggregate metrics
        agg_metrics = self._aggregate_metrics(all_results)

        return {
            'individual_results': all_results,
            'aggregate_metrics': agg_metrics
        }

    def _simulate_trading(self, underlying_data: pd.DataFrame,
                         ticker_data: pd.DataFrame, ticker: str) -> List[Dict[str, Any]]:
        """
        Simulate trading over historical data.

        Args:
            underlying_data: Historical underlying data
            ticker_data: Historical ticker data
            ticker: Ticker symbol

        Returns:
            List of trade records
        """
        trades = []
        position = None

        # Create daily trading loop
        dates = underlying_data.index

        for i, date in enumerate(dates):
            # Skip if we don't have enough history for indicators
            if i < 200:
                continue

            # Get data up to current date
            history_up_to_now = underlying_data.iloc[:i+1]
            ticker_history = ticker_data.iloc[:i+1]
            current_price = ticker_history['close'].iloc[-1]

            # Skip weekends/holidays
            if date.weekday() >= 5:  # Saturday/Sunday
                continue

            # Analyze current state
            signal = self.strategy.analyze_ticker(
                ticker, history_up_to_now, ticker_history, current_price
            )

            # Check if we have an open position
            if position is not None:
                # Check exit conditions
                exit_decision = self.strategy.check_exit(
                    position, history_up_to_now, ticker_history, current_price
                )

                if exit_decision['should_exit']:
                    # Close position
                    exit_trade = {
                        'ticker': ticker,
                        'type': 'SELL',
                        'date': date,
                        'price': current_price,
                        'shares': position['shares'],
                        'entry_price': position['entry_price'],
                        'entry_date': position['entry_date'],
                        'pnl_pct': exit_decision['pnl_pct'],
                        'pnl_abs': exit_decision['pnl_abs'],
                        'exit_reason': exit_decision['reason'],
                        'exit_type': exit_decision['details'].get('exit_type', 'UNKNOWN')
                    }
                    trades.append(exit_trade)
                    position = None

            # Check if we should open a new position
            if position is None and signal['signal'] == 'BUY':
                # Check capacity
                if self.strategy.validate_position_capacity([]):
                    # Open position
                    position = signal['position'].copy()
                    position['entry_date'] = date

                    entry_trade = {
                        'ticker': ticker,
                        'type': 'BUY',
                        'date': date,
                        'price': current_price,
                        'shares': position['shares'],
                        'ml_confidence': signal.get('confidence', 0),
                        'reason': 'Buy signal'
                    }
                    trades.append(entry_trade)

        # Close any open position at end
        if position is not None and len(ticker_data) > 0:
            final_price = ticker_data['close'].iloc[-1]
            pnl_pct = (final_price - position['entry_price']) / position['entry_price'] * 100
            pnl_abs = (final_price - position['entry_price']) * position['shares']

            exit_trade = {
                'ticker': ticker,
                'type': 'SELL',
                'date': ticker_data.index[-1],
                'price': final_price,
                'shares': position['shares'],
                'entry_price': position['entry_price'],
                'entry_date': position['entry_date'],
                'pnl_pct': pnl_pct,
                'pnl_abs': pnl_abs,
                'exit_reason': 'End of backtest period',
                'exit_type': 'PERIOD_END'
            }
            trades.append(exit_trade)

        return trades

    def _calculate_metrics(self, trades: List[Dict[str, Any]],
                          ticker_data: pd.DataFrame, ticker: str) -> Dict[str, Any]:
        """
        Calculate performance metrics from trades.

        Args:
            trades: List of trade records
            ticker_data: Historical price data
            ticker: Ticker symbol

        Returns:
            Dictionary with performance metrics
        """
        if not trades:
            return {
                'total_trades': 0,
                'message': 'No trades executed'
            }

        # Separate buy and sell trades
        buy_trades = [t for t in trades if t['type'] == 'BUY']
        sell_trades = [t for t in trades if t['type'] == 'SELL']

        # Calculate buy-and-hold performance
        start_price = ticker_data['close'].iloc[200] if len(ticker_data) > 200 else ticker_data['close'].iloc[0]
        end_price = ticker_data['close'].iloc[-1]
        buy_hold_return = (end_price / start_price - 1) * 100

        # Calculate strategy performance
        total_return = 0
        winning_trades = 0
        losing_trades = 0
        win_pnls = []
        loss_pnls = []
        hold_days = []

        for trade in trades:
            if trade['type'] == 'SELL':
                total_return += trade['pnl_abs']

                if trade['pnl_pct'] > 0:
                    winning_trades += 1
                    win_pnls.append(trade['pnl_pct'])
                else:
                    losing_trades += 1
                    loss_pnls.append(abs(trade['pnl_pct']))

                # Calculate holding period
                entry_date = trade['entry_date']
                exit_date = trade['date']
                if isinstance(entry_date, str):
                    entry_date = pd.Timestamp(entry_date)
                if isinstance(exit_date, str):
                    exit_date = pd.Timestamp(exit_date)

                hold_days.append((exit_date - entry_date).days)

        # Calculate metrics
        total_trades = len(sell_trades)
        win_rate = winning_trades / total_trades if total_trades > 0 else 0
        avg_win = np.mean(win_pnls) if win_pnls else 0
        avg_loss = np.mean(loss_pnls) if loss_pnls else 0
        avg_hold_days = np.mean(hold_days) if hold_days else 0

        # Calculate CAGR
        start_date = ticker_data.index[200] if len(ticker_data) > 200 else ticker_data.index[0]
        end_date = ticker_data.index[-1]
        years = (end_date - start_date).days / 365.25

        initial_capital = self.config.capital
        final_capital = initial_capital + total_return
        cagr = ((final_capital / initial_capital) ** (1 / years) - 1) * 100 if years > 0 else 0

        # Calculate drawdown
        equity_curve = self._calculate_equity_curve(trades, ticker_data, self.config.capital)
        max_dd, max_dd_duration = self._calculate_drawdown(equity_curve)

        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'average_win_pct': avg_win,
            'average_loss_pct': avg_loss,
            'profit_factor': (winning_trades * avg_win) / (losing_trades * avg_loss) if losing_trades > 0 else float('inf'),
            'total_return_pct': (total_return / initial_capital) * 100,
            'total_return_abs': total_return,
            'cagr': cagr,
            'max_drawdown_pct': max_dd,
            'max_drawdown_duration_days': max_dd_duration,
            'average_hold_days': avg_hold_days,
            'buy_hold_return_pct': buy_hold_return,
            'outperformance_vs_buy_hold': ((total_return / initial_capital) * 100) - buy_hold_return,
            'sharpe_ratio': self._calculate_sharpe_ratio(equity_curve) if len(equity_curve) > 1 else 0,
            'calmar_ratio': abs(cagr / max_dd) if max_dd > 0 else 0
        }

    def _calculate_equity_curve(self, trades: List[Dict[str, Any]],
                               ticker_data: pd.DataFrame,
                               initial_capital: float) -> pd.Series:
        """
        Calculate equity curve over time.

        Args:
            trades: List of trade records
            ticker_data: Historical price data
            initial_capital: Starting capital

        Returns:
            Series with equity values over time
        """
        # Start with initial capital
        equity = pd.Series(initial_capital, index=ticker_data.index)

        current_equity = initial_capital

        for trade in trades:
            if trade['type'] == 'SELL':
                # Update equity from this trade date onward
                trade_date = trade['date']
                current_equity += trade['pnl_abs']

                # Update equity from trade date to end
                equity[trade_date:] = current_equity

        return equity

    def _calculate_drawdown(self, equity_curve: pd.Series) -> Tuple[float, int]:
        """
        Calculate maximum drawdown and duration.

        Args:
            equity_curve: Series with equity values over time

        Returns:
            Tuple of (max_drawdown_percentage, max_drawdown_duration_days)
        """
        if len(equity_curve) < 2:
            return 0.0, 0

        # Calculate running maximum
        running_max = equity_curve.expanding().max()

        # Calculate drawdown
        drawdown = (equity_curve - running_max) / running_max * 100

        max_dd = drawdown.min()

        # Calculate duration of max drawdown
        if max_dd == 0:
            return float(abs(max_dd)), 0

        # Find start and end of max drawdown
        max_dd_idx = drawdown.idxmin()

        # Find peak before drawdown
        peak_before = equity_curve[:max_dd_idx].idxmax()

        # Find recovery after drawdown (back to peak level)
        recovery_mask = equity_curve[max_dd_idx:] >= equity_curve.loc[peak_before]
        if recovery_mask.any():
            recovery_idx = equity_curve[max_dd_idx:][recovery_mask].index[0]
            duration_days = (recovery_idx - peak_before).days
        else:
            duration_days = (equity_curve.index[-1] - peak_before).days

        return float(abs(max_dd)), duration_days

    def _calculate_sharpe_ratio(self, equity_curve: pd.Series,
                               risk_free_rate: float = 0.02) -> float:
        """
        Calculate Sharpe ratio.

        Args:
            equity_curve: Series with equity values
            risk_free_rate: Annual risk-free rate

        Returns:
            Sharpe ratio
        """
        if len(equity_curve) < 2:
            return 0

        # Calculate daily returns
        returns = equity_curve.pct_change().dropna()

        if len(returns) < 2:
            return 0

        # Annualize
        annual_return = returns.mean() * 252
        annual_volatility = returns.std() * np.sqrt(252)

        if annual_volatility == 0:
            return 0

        return (annual_return - risk_free_rate) / annual_volatility

    def _aggregate_metrics(self, all_results: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate aggregate metrics across all tickers."""
        if not all_results:
            return {}

        metrics_list = []
        for ticker, result in all_results.items():
            if 'metrics' in result:
                metrics_list.append(result['metrics'])

        if not metrics_list:
            return {}

        # Calculate averages
        agg_metrics = {}
        for key in metrics_list[0].keys():
            if isinstance(metrics_list[0][key], (int, float)):
                values = [m[key] for m in metrics_list if key in m]
                agg_metrics[f'avg_{key}'] = np.mean(values)
                agg_metrics[f'median_{key}'] = np.median(values)
                agg_metrics[f'min_{key}'] = np.min(values)
                agg_metrics[f'max_{key}'] = np.max(values)

        agg_metrics['total_tickers'] = len(all_results)
        agg_metrics['total_aggregate_trades'] = sum(m.get('total_trades', 0) for m in metrics_list)

        return agg_metrics

    def generate_report(self, results: Dict[str, Any],
                       output_dir: str = "backtest_reports") -> Dict[str, str]:
        """
        Generate backtest report and charts.

        Args:
            results: Backtest results from backtest_all()
            output_dir: Directory to save reports

        Returns:
            Dictionary with paths to generated files
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_files = {}

        # Save JSON report
        report_path = output_path / f"backtest_report_{timestamp}.json"
        with open(report_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        report_files['json_report'] = str(report_path)

        # Generate charts for each ticker
        for ticker, result in results.get('individual_results', {}).items():
            self._generate_ticker_charts(ticker, result, output_path, timestamp)

        # Generate summary CSV
        csv_path = output_path / f"backtest_summary_{timestamp}.csv"
        self._generate_summary_csv(results, csv_path)
        report_files['summary_csv'] = str(csv_path)

        return report_files

    def _generate_ticker_charts(self, ticker: str, result: Dict[str, Any],
                               output_path: Path, timestamp: str):
        """Generate charts for a single ticker."""
        try:
            # Get the price data for this ticker from the backtest
            ticker_data = result.get('price_data', pd.DataFrame())
            trades = result.get('trades', [])

            if len(trades) == 0 or ticker_data.empty:
                logger.warning(f"No trades or price data for {ticker}, skipping charts")
                return

            # Equity curve
            equity_curve = self._calculate_equity_curve(
                trades,
                ticker_data,
                self.config.capital
            )

            if len(equity_curve) > 1:
                plt.figure(figsize=(12, 6))
                plt.plot(equity_curve.index, equity_curve.values)
                plt.title(f"{ticker} - Equity Curve")
                plt.xlabel("Date")
                plt.ylabel("Equity (CAD)")
                plt.grid(True, alpha=0.3)

                chart_path = output_path / f"{ticker}_equity_curve_{timestamp}.png"
                plt.savefig(chart_path, dpi=100, bbox_inches='tight')
                plt.close()

        except Exception as e:
            logger.error(f"Error generating charts for {ticker}: {e}")

    def _generate_summary_csv(self, results: Dict[str, Any], csv_path: Path):
        """Generate summary CSV with key metrics."""
        try:
            rows = []

            for ticker, result in results.get('individual_results', {}).items():
                metrics = result.get('metrics', {})
                row = {
                    'ticker': ticker,
                    'underlying': result.get('underlying', ''),
                    'period': result.get('period', ''),
                    'total_trades': metrics.get('total_trades', 0),
                    'win_rate': metrics.get('win_rate', 0),
                    'cagr': metrics.get('cagr', 0),
                    'total_return_pct': metrics.get('total_return_pct', 0),
                    'max_drawdown_pct': metrics.get('max_drawdown_pct', 0),
                    'buy_hold_return_pct': metrics.get('buy_hold_return_pct', 0),
                    'outperformance': metrics.get('outperformance_vs_buy_hold', 0)
                }
                rows.append(row)

            df = pd.DataFrame(rows)
            df.to_csv(csv_path, index=False)

        except Exception as e:
            logger.error(f"Error generating summary CSV: {e}")


def main():
    """Main entry point for backtesting."""
    import argparse

    parser = argparse.ArgumentParser(description="Backtest swing trading strategy")
    parser.add_argument("--ticker", type=str, help="Specific ticker to backtest")
    parser.add_argument("--start-date", type=str, default="2020-01-01",
                       help="Start date for backtest (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, help="End date for backtest (YYYY-MM-DD)")
    parser.add_argument("--all", action="store_true",
                       help="Backtest all tickers in watchlist")
    parser.add_argument("--output-dir", type=str, default="backtest_reports",
                       help="Directory for output reports")

    args = parser.parse_args()

    backtester = Backtester()

    if args.all:
        logger.info("Backtesting all tickers...")
        results = backtester.backtest_all(args.start_date, args.end_date)
    elif args.ticker:
        logger.info(f"Backtesting {args.ticker}...")
        results = backtester.backtest_ticker(args.ticker, args.start_date, args.end_date)
        results = {'individual_results': {args.ticker: results}}
    else:
        logger.error("Please specify --ticker or --all")
        return

    # Generate report
    report_files = backtester.generate_report(results, args.output_dir)

    logger.info("Backtest complete!")
    logger.info(f"JSON report: {report_files.get('json_report', 'Not generated')}")
    logger.info(f"Summary CSV: {report_files.get('summary_csv', 'Not generated')}")

    # Print summary
    if 'aggregate_metrics' in results:
        metrics = results['aggregate_metrics']
        logger.info("\n=== AGGREGATE METRICS ===")
        logger.info(f"Tickers analyzed: {metrics.get('total_tickers', 0)}")
        logger.info(f"Total trades: {metrics.get('total_aggregate_trades', 0)}")
        logger.info(f"Average CAGR: {metrics.get('avg_cagr', 0):.1f}%")
        logger.info(f"Average max drawdown: {metrics.get('avg_max_drawdown_pct', 0):.1f}%")
        logger.info(f"Average win rate: {metrics.get('avg_win_rate', 0):.1%}")

    for ticker, result in results.get('individual_results', {}).items():
        metrics = result.get('metrics', {})
        logger.info(f"\n=== {ticker.upper()} ===")
        logger.info(f"Trades: {metrics.get('total_trades', 0)}")
        logger.info(f"Win rate: {metrics.get('win_rate', 0):.1%}")
        logger.info(f"CAGR: {metrics.get('cagr', 0):.1f}%")
        logger.info(f"Total return: {metrics.get('total_return_pct', 0):.1f}%")
        logger.info(f"Max drawdown: {metrics.get('max_drawdown_pct', 0):.1f}%")
        logger.info(f"Buy & hold: {metrics.get('buy_hold_return_pct', 0):.1f}%")
        logger.info(f"Outperformance: {metrics.get('outperformance_vs_buy_hold', 0):.1f}%")

    logger.info("\n⚠️ IMPORTANT DISCLAIMERS:")
    logger.info("- Past performance does not guarantee future results")
    logger.info("- Backtest results may overfit to historical data")
    logger.info("- Real trading includes slippage, commissions, and data delays not fully captured")
    logger.info("- Paper trade for 1-2 months before using real money")


if __name__ == "__main__":
    main()
