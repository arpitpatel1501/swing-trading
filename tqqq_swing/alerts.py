"""Alert system for sending trading signals via Telegram and ntfy."""

import requests
import logging
import os
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class TelegramAlert:
    """Send alerts via Telegram bot."""

    def __init__(self, bot_token: str, chat_id: str):
        """
        Initialize Telegram bot.

        Args:
            bot_token: Telegram bot token from BotFather
            chat_id: Target chat ID
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_url = f"https://api.telegram.org/bot{bot_token}"

    def send_message(self, message: str, parse_mode: str = "Markdown") -> bool:
        """
        Send a message via Telegram.

        Args:
            message: Message text to send
            parse_mode: Parse mode (Markdown or HTML)

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            url = f"{self.api_url}/sendMessage"
            data = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": parse_mode
            }

            response = requests.post(url, json=data, timeout=30)
            response.raise_for_status()

            result = response.json()
            if result.get('ok'):
                logger.info(f"Telegram message sent to {self.chat_id}")
                return True
            else:
                logger.error(f"Telegram API error: {result}")
                return False

        except requests.exceptions.RequestException as e:
            logger.error(f"Error sending Telegram message: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending Telegram message: {e}")
            return False

    def send_alert(self, signal: Dict[str, Any], config) -> bool:
        """
        Format and send a trading signal alert.

        Args:
            signal: Signal dictionary from strategy
            config: Configuration object

        Returns:
            True if sent successfully, False otherwise
        """
        ticker = signal.get('ticker', 'UNKNOWN')
        signal_type = signal.get('signal', 'HOLD')
        current_price = signal.get('current_price', 0)

        # Build message
        if signal_type == 'BUY':
            message = self._format_buy_alert(signal, config)
        elif signal_type == 'SELL':
            message = self._format_sell_alert(signal, config)
        elif signal_type == 'CASH':
            message = self._format_cash_alert(signal, config)
        else:
            message = self._format_hold_alert(signal, config)

        return self.send_message(message)

    def _format_buy_alert(self, signal: Dict[str, Any], config) -> str:
        """Format BUY signal alert."""
        pos = signal.get('position', {})
        details = signal.get('details', {})

        confidence = signal.get('confidence', 0) * 100
        regime = details.get('regime', {})
        pullback = details.get('pullback', {})

        # Build rationale
        rationale_parts = []

        if regime.get('regime_on'):
            rationale_parts.append("Nasdaq is above its 50/200-day trend")
        if pullback.get('is_pullback'):
            rsi = pullback.get('rsi', 0)
            if rsi < config.rsi_oversold:
                rationale_parts.append(f"short-term oversold (RSI={rsi:.0f})")
            else:
                rationale_parts.append("consecutive down days")

        rationale = ", ".join(rationale_parts) if rationale_parts else "Signal conditions met"

        # Check for news warning
        news = details.get('news_veto', {})
        news_note = ""
        if news.get('confidence', 0) > 0:
            news_note = f"\n⚠️ News note: {news.get('reason', '')}"

        message = f"""📈 *BUY {ticker}*

💰 ~{pos.get('shares', 0)} shares near ${pos.get('entry_price', 0):.2f}
   (about ${pos.get('position_value', 0):.0f} of your ${config.capital:.0f})

📉 Stop ${pos.get('stop_price', 0):.2f} (max loss about ${pos.get('max_loss', 0):.0f})
🎯 Target ${pos.get('target_price', 0):.2f}

📊 {rationale}
🧠 Model confidence {confidence:.0f}%{news_note}

_Not financial advice. Trade at your own risk._
"""
        return message

    def _format_sell_alert(self, signal: Dict[str, Any], config) -> str:
        """Format SELL signal alert."""
        pos = signal.get('position', {})
        details = signal.get('details', {})

        pnl_pct = details.get('pnl_pct', 0)
        pnl_abs = details.get('pnl_abs', 0)
        exit_reason = details.get('exit_reason', 'Signal generated')

        message = f"""📉 *SELL {ticker}*

💰 {pos.get('shares', 0)} shares at ${pos.get('exit_price', 0):.2f}
   P&L: {pnl_pct:+.1f}% (${pnl_abs:+,.0f})

📋 Reason: {exit_reason}

_Not financial advice._
"""
        return message

    def _format_cash_alert(self, signal: Dict[str, Any], config) -> str:
        """Format CASH (regime off) alert."""
        ticker = signal.get('ticker', 'UNKNOWN')
        details = signal.get('details', {})
        reason = details.get('reason', 'Market conditions not favorable')

        message = f"""💵 *CASH {ticker}*

⏸️ Position closed: regime turned OFF
📋 Reason: {reason}

_Not financial advice._
"""
        return message

    def _format_hold_alert(self, signal: Dict[str, Any], config) -> str:
        """Format HOLD signal alert."""
        ticker = signal.get('ticker', 'UNKNOWN')
        details = signal.get('details', {})
        reason = details.get('reason', 'No clear signal')

        message = f"""⏸️ *HOLD {ticker}*

📋 Status: {reason}

_Not financial advice._
"""
        return message

    def send_heartbeat(self, all_signals: List[Dict[str, Any]], config) -> bool:
        """
        Send daily heartbeat summary.

        Args:
            all_signals: List of signal dictionaries
            config: Configuration object

        Returns:
            True if sent successfully, False otherwise
        """
        open_positions = [s for s in all_signals if s.get('signal') == 'BUY']
        watchlist = [s.get('ticker') for s in all_signals]

        message = f"""📊 *Daily Heartbeat - {datetime.now().strftime('%Y-%m-%d')}*

👀 Watchlist: {', '.join(watchlist)}
📈 Open positions: {len(open_positions)}
⏰ Scan time: {datetime.now().strftime('%H:%M')} UTC

_Not financial advice._
"""
        return self.send_message(message)


class NtfyAlert:
    """Send alerts via ntfy.sh."""

    def __init__(self, topic: str):
        """
        Initialize ntfy alert.

        Args:
            topic: ntfy.sh topic name
        """
        self.topic = topic
        self.base_url = "https://ntfy.sh"

    def send_message(self, title: str, message: str, priority: int = 3) -> bool:
        """
        Send a message via ntfy.

        Args:
            title: Message title
            message: Message body
            priority: Priority (1-5)

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            url = f"{self.base_url}/{self.topic}"
            data = {
                "topic": self.topic,
                "title": title,
                "message": message,
                "priority": priority
            }

            response = requests.post(url, json=data, timeout=30)
            response.raise_for_status()

            logger.info(f"Ntfy message sent to topic {self.topic}")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"Error sending ntfy message: {e}")
            return False

    def send_alert(self, signal: Dict[str, Any]) -> bool:
        """Send a trading signal alert."""
        ticker = signal.get('ticker', 'UNKNOWN')
        signal_type = signal.get('signal', 'HOLD')

        # Map signal to emoji
        emoji_map = {
            'BUY': '📈',
            'SELL': '📉',
            'CASH': '💵',
            'HOLD': '⏸️'
        }

        emoji = emoji_map.get(signal_type, '⚠️')
        title = f"{emoji} {signal_type} {ticker}"

        # Brief message
        if signal_type == 'BUY':
            pos = signal.get('position', {})
            price = pos.get('entry_price', 0)
            shares = pos.get('shares', 0)
            message = f"~{shares} shares @ ${price:.2f}"
        elif signal_type == 'SELL':
            details = signal.get('details', {})
            pnl = details.get('pnl_pct', 0)
            message = f"P&L: {pnl:+.1f}%"
        else:
            message = signal.get('details', {}).get('reason', 'No action')

        return self.send_message(title, message)


class AlertManager:
    """Manage multiple alert channels."""

    def __init__(self, config, telegram_enabled: bool = True, ntfy_enabled: bool = False):
        """
        Initialize alert manager.

        Args:
            config: Configuration object
            telegram_enabled: Enable Telegram alerts
            ntfy_enabled: Enable ntfy alerts
        """
        self.config = config
        self.telegram_enabled = telegram_enabled and config.alert_telegram_enabled
        self.ntfy_enabled = ntfy_enabled and config.alert_ntfy_enabled

        # Initialize Telegram
        self.telegram = None
        if self.telegram_enabled:
            bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
            chat_id = os.environ.get('TELEGRAM_CHAT_ID')

            if bot_token and chat_id:
                self.telegram = TelegramAlert(bot_token, chat_id)
                logger.info("Telegram alerts enabled")
            else:
                logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set")
                self.telegram_enabled = False

        # Initialize ntfy
        self.ntfy = None
        if self.ntfy_enabled:
            topic = os.environ.get('NTFY_TOPIC')

            if topic:
                self.ntfy = NtfyAlert(topic)
                logger.info(f"Ntfy alerts enabled for topic: {topic}")
            else:
                logger.warning("NTFY_TOPIC not set")
                self.ntfy_enabled = False

    def send_signal_alert(self, signal: Dict[str, Any]) -> bool:
        """
        Send a signal alert to all enabled channels.

        Args:
            signal: Signal dictionary from strategy

        Returns:
            True if at least one alert was sent successfully
        """
        success = False

        if self.telegram and self.telegram_enabled:
            if self.telegram.send_alert(signal, self.config):
                success = True

        if self.ntfy and self.ntfy_enabled:
            if self.ntfy.send_alert(signal):
                success = True

        return success

    def send_warning(self, message: str) -> bool:
        """
        Send a warning message.

        Args:
            message: Warning message

        Returns:
            True if sent successfully
        """
        success = False

        if self.telegram:
            full_message = f"""⚠️ *WARNING*

{message}

_Not financial advice._
"""
            if self.telegram.send_message(full_message):
                success = True

        return success

    def send_heartbeat(self, all_signals: List[Dict[str, Any]]) -> bool:
        """
        Send daily heartbeat summary.

        Args:
            all_signals: List of signal dictionaries

        Returns:
            True if sent successfully
        """
        if self.telegram:
            return self.telegram.send_heartbeat(all_signals, self.config)
        return False

    def should_send_alert(self, new_signal: str, old_signal: str,
                         force_heartbeat: bool = False) -> bool:
        """
        Determine if an alert should be sent.

        Args:
            new_signal: New signal type
            old_signal: Previous signal type
            force_heartbeat: Force heartbeat regardless of signal change

        Returns:
            True if alert should be sent
        """
        # Always send on signal change
        if new_signal != old_signal:
            return True

        # Send heartbeat if forced
        if force_heartbeat:
            return True

        return False