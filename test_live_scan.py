#!/usr/bin/env python3
"""Test the live scanner with Telegram alerts."""

import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables from .env file BEFORE importing anything
env_file = Path(__file__).parent.parent / '.env'
if env_file.exists():
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                if value:  # Only set if not empty
                    os.environ[key] = value

# Now add to path and import
sys.path.insert(0, str(Path(__file__).parent.parent / 'tqqq_swing'))

from tqqq_swing.scan import main

# Run with --force flag to override market hours check
sys.argv = ['scan.py', '--force']

if __name__ == "__main__":
    print("=" * 70)
    print("RUNNING LIVE SCANNER TEST")
    print("=" * 70)
    print()
    print("This will:")
    print("1. Analyze TQQQ.TO (even though market is closed)")
    print("2. Send real Telegram alert with the signal")
    print("3. Update state.json")
    print()
    print("Make sure your .env file has:")
    print("  TELEGRAM_BOT_TOKEN=your_bot_token")
    print("  TELEGRAM_CHAT_ID=6408273447")
    print()
    print("=" * 70)
    print()

    main()
