"""
TrendGuard AI — WATCH Monitor Runner

Manual command-line runner.

IMPORTANT:
    This runner does not have the Telegram Application object,
    so a QUALIFIED signal can pass the safety gate but cannot
    be broadcast from this standalone runner.

The real scheduler should pass app.bot.
"""

from __future__ import annotations

import asyncio
import logging

from watch_monitor import (
    monitor_watched_setups,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s - "
        "%(name)s - "
        "%(levelname)s - "
        "%(message)s"
    ),
)


async def main():

    print()
    print("=" * 70)
    print("TRENDGUARD WATCH MONITOR")
    print("=" * 70)
    print()

    try:

        result = (
            await monitor_watched_setups(
                bot=None,
            )
        )

    except Exception as exc:

        logging.getLogger(
            "run_watch_monitor"
        ).error(
            "WATCH monitor failed: %s",
            exc,
            exc_info=True,
        )

        print(
            "❌ WATCH monitor error:",
            exc,
        )

        return

    print()
    print("=" * 70)
    print("WATCH MONITOR RESULT")
    print("=" * 70)

    for key, value in result.items():

        print(
            f"{key}: {value}"
        )

    print()

    if result.get(
        "manual_sent",
        0,
    ) > 0:

        print(
            "✅ Manual signal delivered."
        )

    elif result.get(
        "qualified",
        0,
    ) > 0:

        print(
            "✅ Qualified signal found."
        )

        print(
            "⚠️ Standalone runner has no Telegram "
            "Application bot instance, so no "
            "Telegram message was sent."
        )

    elif result.get(
        "watched",
        0,
    ) > 0:

        print(
            "⏳ WATCH setups remain under monitoring."
        )

    else:

        print(
            "ℹ️ No active WATCH setups."
        )

    print()

    print(
        "⚠️ NO MT5 ORDER WAS SENT."
    )

    print("=" * 70)


if __name__ == "__main__":

    asyncio.run(
        main()
    )