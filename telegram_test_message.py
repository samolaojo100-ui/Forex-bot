"""
TrendCraft — Telegram Delivery Test

This sends ONE test Telegram message.

It does NOT:
    - scan the market
    - validate a trade
    - connect to MT5
    - place an order
"""

from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
from telegram import Bot


load_dotenv(
    override=True
)


async def main() -> None:

    token = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        "",
    ).strip()

    approved_ids = os.getenv(
        "TELEGRAM_APPROVED_CHAT_IDS",
        "",
    ).strip()

    if not token:

        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing from .env"
        )

    if not approved_ids:

        raise RuntimeError(
            "TELEGRAM_APPROVED_CHAT_IDS is missing from .env"
        )

    try:

        chat_id = int(
            approved_ids.split(",")[0].strip()
        )

    except ValueError as exc:

        raise RuntimeError(
            "TELEGRAM_APPROVED_CHAT_IDS must contain "
            "numeric Telegram chat IDs."
        ) from exc

    bot = Bot(
        token=token
    )

    me = await bot.get_me()

    print(
        f"Bot connected: @{me.username}"
    )

    message = await bot.send_message(
        chat_id=chat_id,
        text=(
            "🟩 *TrendCraft Telegram Test*\n\n"
            "✅ Bot connection works.\n"
            "✅ Your Telegram chat ID is configured.\n"
            "✅ Your TrendCraft account has Telegram enabled.\n"
            "✅ Manual notification path is ready.\n\n"
            "⚠️ No MT5 order was sent."
        ),
        parse_mode="Markdown",
    )

    print()
    print(
        "✅ TELEGRAM TEST MESSAGE SENT"
    )

    print(
        f"message_id: {message.message_id}"
    )


if __name__ == "__main__":

    asyncio.run(
        main()
    )