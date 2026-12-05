"""News and sentiment analysis for trading veto layer."""

import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import logging
import re
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class VADERSentiment:
    """Simple keyword-based sentiment analyzer as fallback."""

    def __init__(self):
        """Initialize with sentiment word lists."""
        # Positive words
        self.positive_words = {
            'bullish', 'buy', 'gains', 'rally', 'up', 'strong', 'profit',
            'growth', 'positive', 'upgrade', 'outperform', 'beat', 'surpass',
            'exceed', 'roster', 'expanding', 'growth', 'recovery', 'boom'
        }

        # Negative words
        self.negative_words = {
            'bearish', 'sell', 'down', 'loss', 'falls', 'weak', 'downgrade',
            'underperform', 'miss', 'fall', 'decline', 'crash', 'collapse',
            'recession', 'warning', 'risk', 'concern', 'debt', 'cut', 'layoff'
        }

    def analyze(self, text: str) -> Dict[str, Any]:
        """
        Analyze sentiment of text using keywords.

        Args:
            text: Text to analyze

        Returns:
            Dictionary with sentiment analysis
        """
        if not text:
            return {
                'risk': 'neutral',
                'confidence': 0.5,
                'reason': 'No text to analyze'
            }

        text_lower = text.lower()

        positive_count = sum(1 for word in self.positive_words if word in text_lower)
        negative_count = sum(1 for word in self.negative_words if word in text_lower)

        # Calculate sentiment score
        total = positive_count + negative_count
        if total == 0:
            score = 0
        else:
            score = (positive_count - negative_count) / total

        # Determine risk level
        if score > 0.3:
            risk = 'risk_on'
            confidence = min(0.9, 0.5 + abs(score) * 0.4)
            reason = f'Positive sentiment detected ({positive_count} positive, {negative_count} negative words)'
        elif score < -0.3:
            risk = 'risk_off'
            confidence = min(0.9, 0.5 + abs(score) * 0.4)
            reason = f'Negative sentiment detected ({positive_count} positive, {negative_count} negative words)'
        else:
            risk = 'neutral'
            confidence = 0.5
            reason = 'Neutral sentiment'

        return {
            'risk': risk,
            'confidence': confidence,
            'reason': reason,
            'positive_words': positive_count,
            'negative_words': negative_count
        }


class NewsService:
    """Fetch and analyze news for sentiment-based veto."""

    def __init__(self, config, api_key: Optional[str] = None):
        """
        Initialize news service.

        Args:
            config: Configuration object
            api_key: Gemini API key (REQUIRED for news veto to work)
        """
        self.config = config
        self.vader = VADERSentiment()
        self.gemini_api_key = api_key

        # Gemini API is REQUIRED for news veto
        if not self.gemini_api_key:
            logger.warning("GEMINI_API_KEY not set - news veto will be disabled")

    def get_sentiment(self) -> Dict[str, Any]:
        """
        Get current market sentiment from news.

        Returns:
            Dictionary with risk level, confidence, and reason

        Note: Requires GEMINI_API_KEY to be set. Without it, returns neutral.
        """
        # Check if Gemini API key is available
        if not self.gemini_api_key:
            return {
                'risk': 'neutral',
                'confidence': 0.0,
                'reason': 'GEMINI_API_KEY not configured'
            }

        # Try Gemini analysis
        gemini_result = self._analyze_with_gemini()
        if gemini_result:
            return gemini_result

        # Fallback to VADER keyword analysis
        logger.warning("Gemini analysis failed, falling back to VADER")
        return self._analyze_with_vader()

    def _get_news_headlines(self, hours_back: int = 24) -> List[str]:
        """
        Fetch recent headlines from RSS feeds.

        Args:
            hours_back: How many hours of news to fetch

        Returns:
            List of headlines
        """
        headlines = []

        # RSS feeds to query
        feeds = [
            "https://news.google.com/rss/search?q=nasdaq",
            "https://news.google.com/rss/search?q=federal+reserve",
            "https://news.google.com/rss/search?q=cpi",
            "https://news.google.com/rss/search?q=nvidia+earnings",
            "https://news.google.com/rss/search?q=tariffs",
            "https://news.google.com/rss/search?q=nasdaq+100",
            "https://news.google.com/rss/search?q=tech+sector",
        ]

        cutoff = datetime.now() - timedelta(hours=hours_back)

        for feed_url in feeds:
            try:
                response = requests.get(feed_url, timeout=15)
                response.raise_for_status()

                # Parse XML
                root = ET.fromstring(response.content)

                for item in root.findall('.//item'):
                    # Get publication date
                    pub_date_elem = item.find('pubDate')
                    if pub_date_elem is None:
                        continue

                    pub_date_str = pub_date_elem.text
                    try:
                        # Parse date (format: "Mon, 02 Jan 2006 15:04:05 -0700")
                        pub_date = datetime.strptime(
                            pub_date_str[:25], "%a, %d %b %Y %H:%M:%S"
                        )

                        # Check if within time window
                        if pub_date < cutoff:
                            continue

                        # Get headline
                        title_elem = item.find('title')
                        if title_elem is not None:
                            headlines.append(title_elem.text)

                    except (ValueError, TypeError):
                        continue

            except requests.exceptions.RequestException as e:
                logger.warning(f"Error fetching feed {feed_url}: {e}")
                continue

        return headlines

    def _analyze_with_vader(self) -> Dict[str, Any]:
        """
        Analyze sentiment using VADER keyword-based approach.

        Returns:
            Dictionary with risk level, confidence, and reason
        """
        headlines = self._get_news_headlines(self.config.news_lookback_hours)

        if not headlines:
            return {
                'risk': 'neutral',
                'confidence': 0.5,
                'reason': 'No recent news found'
            }

        # Analyze each headline
        positive_count = 0
        negative_count = 0
        total_count = 0

        for headline in headlines:
            result = self.vader.analyze(headline)
            total_count += 1

            if result['risk'] == 'risk_on':
                positive_count += 1
            elif result['risk'] == 'risk_off':
                negative_count += 1

        # Calculate aggregate sentiment
        if total_count == 0:
            return {
                'risk': 'neutral',
                'confidence': 0.5,
                'reason': 'No analyzable news'
            }

        # Calculate score
        score = (positive_count - negative_count) / total_count

        # Determine risk level
        if score > 0.3:
            risk = 'risk_on'
            confidence = min(0.9, 0.5 + abs(score) * 0.4)
            reason = f'Market sentiment: {positive_count} positive, {negative_count} negative headlines'
        elif score < -0.3:
            risk = 'risk_off'
            confidence = min(0.9, 0.5 + abs(score) * 0.4)
            reason = f'Market sentiment: {negative_count} negative, {positive_count} positive headlines'
        else:
            risk = 'neutral'
            confidence = 0.5
            reason = 'Neutral market sentiment'

        return {
            'risk': risk,
            'confidence': confidence,
            'reason': reason,
            'news_count': total_count
        }

    def _analyze_with_gemini(self) -> Optional[Dict[str, Any]]:
        """
        Analyze sentiment using Google Gemini API.

        Returns:
            Dictionary with risk level, confidence, and reason, or None on error
        """
        if not self.gemini_api_key:
            return None

        headlines = self._get_news_headlines(self.config.news_lookback_hours)

        if not headlines:
            return {
                'risk': 'neutral',
                'confidence': 0.5,
                'reason': 'No recent news found'
            }

        # Create prompt
        prompt = f"""Analyze the market sentiment from these recent headlines.
Return a JSON object with:
- risk: "risk_on", "neutral", or "risk_off"
- confidence: number from 0 to 1
- reason: brief explanation

Headlines:
{" | ".join(headlines[:10])}  # Limit to 10 headlines
"""

        try:
            # Use Gemini API - v1beta for free tier access
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={self.gemini_api_key}"

            payload = {
                "contents": [{
                    "parts": [{"text": prompt}]
                }],
                "generationConfig": {
                    "temperature": 0.1,
                    "maxOutputTokens": 256
                }
            }

            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()

            result = response.json()

            # Extract text response
            text = result['candidates'][0]['content']['parts'][0]['text']

            # Try to parse as JSON
            try:
                # Clean up JSON (may have markdown code blocks)
                json_start = text.find('{')
                json_end = text.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    json_str = text[json_start:json_end]
                    data = eval(json_str)

                    return {
                        'risk': data.get('risk', 'neutral'),
                        'confidence': float(data.get('confidence', 0.5)),
                        'reason': data.get('reason', 'Gemini analysis')
                    }
            except:
                pass

            # Fallback to keyword analysis
            return self._analyze_with_vader()

        except requests.exceptions.RequestException as e:
            logger.error(f"Gemini API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Error analyzing with Gemini: {e}")
            return None

    def is_major_event_day(self) -> bool:
        """
        Check if today is a major economic event day.

        Returns:
            True if a major event day
        """
        # Check for known event types
        today = datetime.now()
        weekday = today.weekday()

        # FOMC meetings typically on specific days
        # CPI usually on 10th-15th of month
        # Jobs report usually on first Friday

        if weekday == 4:  # Friday
            if today.day <= 7:  # First Friday
                return True

        if 10 <= today.day <= 15:  # CPI release window
            return True

        return False
