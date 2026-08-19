from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
from telegram import Bot


load_dotenv(override=True)


async def main():
    token = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        "",
    ).strip()

    if not token:
        print("TELEGRAM_BOT_TOKEN is missing.")
        return

    bot = Bot(token=token)

    print("Testing Telegram bot...")

    me = await bot.get_me()

    print()
    print("BOT OK")
    print("username:", me.username)
    print("name:", me.first_name)

    updates = await bot.get_updates(
        timeout=5,
        limit=20,
    )

    print()
    print("Updates found:", len(updates))

    seen = set()

    for update in updates:

        message = update.message

        if message is None:
            continue

        chat = message.chat

        if chat.id in seen:
            continue

        seen.add(chat.id)

        print()
        print("CHAT FOUND")
        print("chat_id:", chat.id)
        print("chat_type:", chat.type)
        print("name:", chat.first_name or "")
        print("username:", chat.username or "")

    print()
    print("Diagnostic complete.")


if __name__ == "__main__":
    asyncio.run(main())