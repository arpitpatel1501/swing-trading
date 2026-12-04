#!/usr/bin/env python3
"""
Helper script to get your Telegram chat ID.

Instructions:
1. Create a bot with @BotFather on Telegram
2. Get your bot token
3. Start a chat with your bot (send /start)
4. Run this script with your bot token:
   python scripts/get_telegram_chat_id.py YOUR_BOT_TOKEN
"""

import sys
import requests


def get_chat_id(bot_token: str):
    """Get chat ID from recent messages."""
    url = f"https://api.telegram.org/bot{bot_token}/getUpdates"

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        data = response.json()

        if not data.get('ok'):
            print(f"Error: {data}")
            return

        updates = data.get('result', [])

        if not updates:
            print("No messages found. Send a message to your bot first!")
            return

        # Get unique chat IDs
        chat_ids = set()
        for update in updates:
            message = update.get('message') or update.get('channel_post')
            if message and 'chat' in message:
                chat_id = message['chat']['id']
                chat_type = message['chat'].get('type', 'unknown')
                chat_ids.add((chat_id, chat_type))

        if chat_ids:
            print("\nFound chat IDs:")
            for chat_id, chat_type in chat_ids:
                print(f"  Chat ID: {chat_id} (type: {chat_type})")
                print(f"  → Use this in GitHub Secrets as TELEGRAM_CHAT_ID")
        else:
            print("No valid chat IDs found in messages.")

    except requests.exceptions.RequestException as e:
        print(f"Network error: {e}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    bot_token = sys.argv[1]
    get_chat_id(bot_token)