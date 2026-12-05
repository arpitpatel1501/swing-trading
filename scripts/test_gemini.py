#!/usr/bin/env python3
"""Test script to verify Gemini API is working."""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables from .env file
env_file = project_root / '.env'
if env_file.exists():
    print(f"Loading .env from: {env_file}")
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                if value:  # Only set if not empty
                    os.environ[key] = value
                    print(f"  Set {key}")

from tqqq_swing.config import Config
from tqqq_swing.news import NewsService

def test_news_veto():
    """Test the news veto system."""
    print("=" * 70)
    print("TESTING NEWS VETO SYSTEM")
    print("=" * 70)
    print()

    # Check if API key is set
    api_key = os.environ.get('GEMINI_API_KEY')
    print(f"GEMINI_API_KEY: {'SET ✓' if api_key else 'NOT SET ✗'}")
    print()

    if not api_key:
        print("⚠️  WARNING: GEMINI_API_KEY not set!")
        print("   The news veto will not work.")
        print()
        print("To set it up:")
        print("1. Go to https://aistudio.google.com/app/apikey")
        print("2. Create an API key")
        print("2. Add to your .env file:")
        print("   GEMINI_API_KEY=your_key_here")
        print()
        return False

    # Initialize and test
    print("Loading config...")
    config = Config()

    print("Initializing NewsService...")
    news_service = NewsService(config, api_key=api_key)

    print("\nFetching news and analyzing sentiment...")
    print("(This may take a few seconds)")
    print()

    sentiment = news_service.get_sentiment()

    print("=" * 70)
    print("RESULTS:")
    print("=" * 70)
    print(f"Risk Level: {sentiment.get('risk', 'N/A')}")
    print(f"Confidence: {sentiment.get('confidence', 0):.0%}")
    print(f"Reason: {sentiment.get('reason', 'N/A')}")
    print()

    # Check veto status
    veto_threshold = config.news_veto_confidence_threshold
    is_risk_off = sentiment.get('risk') == 'risk_off'
    confidence = sentiment.get('confidence', 0)
    should_veto = is_risk_off and confidence > veto_threshold

    print("=" * 70)
    print("VETO STATUS:")
    print("=" * 70)
    print(f"Risk: {'risk_off ✓ (will VETO BUY)' if is_risk_off else 'risk_on or neutral'}")
    print(f"Confidence: {confidence:.0%} (threshold: {veto_threshold:.0%})")
    print()

    if is_risk_off and confidence > 0.6:
        print("⚠️  WARNING: Market risk detected. BUY signals will be blocked.")
        print("   Reason: " + sentiment.get('reason', 'Risk-off sentiment'))

    print()
    print("=" * 70)
    print("TEST PASSED ✓")
    print("=" * 70)

    return True

if __name__ == "__main__":
    success = test_news_veto()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    success = test_news_veto()
    sys.exit(0 if success else 1)