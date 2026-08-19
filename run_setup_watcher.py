"""
TrendGuard AI — Setup Watcher Runner

Scans the configured market pairs and updates the persistent
WATCH / QUALIFIED setup list.

IMPORTANT:
    This module does NOT place MT5 orders.
"""

from __future__ import annotations

import asyncio
import logging

from config import ALL_PAIRS, CRYPTO_PAIRS
from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair
from setup_watcher import (
    update_from_signal,
    watcher_summary,
)


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s - "
        "%(name)s - "
        "%(levelname)s - "
        "%(message)s"
    ),
)

logger = logging.getLogger(
    "setup_watcher_runner"
)


# ============================================================
# CONFIGURATION
# ============================================================

# This is only used for the signal/risk calculations during
# the watcher test.
#
# Later this will come directly from the connected user's
# account instead of being hard-coded.
TEST_BALANCE = 1208.89


# ============================================================
# MAIN
# ============================================================

async def main() -> None:

    # --------------------------------------------------------
    # Build unique pair list
    # --------------------------------------------------------

    pairs = list(
        dict.fromkeys(
            ALL_PAIRS + CRYPTO_PAIRS
        )
    )

    print()
    print("=" * 80)
    print("TRENDGUARD SETUP WATCHER")
    print("=" * 80)

    print(
        "Pairs:",
        pairs,
    )

    print()

    # --------------------------------------------------------
    # Fetch market data
    # --------------------------------------------------------

    try:

        data_map = await fetch_multiple_pairs(
            pairs
        )

    except Exception as exc:

        logger.error(
            "Market-data fetch failed: %s",
            exc,
            exc_info=True,
        )

        return

    print(
        "Fetched:",
        len(data_map),
        "/",
        len(pairs),
    )

    print()

    # --------------------------------------------------------
    # Counters
    # --------------------------------------------------------

    watch_count = 0
    qualified_count = 0
    ignored_count = 0
    error_count = 0

    # --------------------------------------------------------
    # Analyze every pair
    # --------------------------------------------------------

    for pair in pairs:

        pair_data = data_map.get(
            pair
        )

        if not pair_data:

            print(
                f"{pair:10s} → NO DATA"
            )

            continue

        try:

            signal = await analyze_pair(
                pair,
                pair_data,
                TEST_BALANCE,
            )

        except Exception as exc:

            error_count += 1

            logger.error(
                "%s signal-analysis error: %s",
                pair,
                exc,
                exc_info=True,
            )

            print(
                f"{pair:10s} → ERROR"
            )

            continue

        # ----------------------------------------------------
        # Update persistent watcher
        # ----------------------------------------------------

        try:

            watch_entry = (
                update_from_signal(
                    signal
                )
            )

        except Exception as exc:

            error_count += 1

            logger.error(
                "%s watcher update error: %s",
                pair,
                exc,
                exc_info=True,
            )

            print(
                f"{pair:10s} → WATCHER ERROR"
            )

            continue

        # ----------------------------------------------------
        # Ignored
        # ----------------------------------------------------

        if watch_entry is None:

            ignored_count += 1

            print(
                f"{pair:10s} "
                f"{signal.direction:5s} "
                f"{float(signal.confidence):5.1f}% "
                f"→ IGNORE"
            )

            reasons = getattr(
                signal,
                "no_trade_reasons",
                [],
            )

            if reasons:

                for reason in reasons[:3]:

                    print(
                        "   ",
                        reason,
                    )

            continue

        # ----------------------------------------------------
        # WATCH
        # ----------------------------------------------------

        if (
            watch_entry.status
            == "WATCH"
        ):

            watch_count += 1

        # ----------------------------------------------------
        # QUALIFIED
        # ----------------------------------------------------

        elif (
            watch_entry.status
            == "QUALIFIED"
        ):

            qualified_count += 1

        # ----------------------------------------------------
        # Output
        # ----------------------------------------------------

        print(
            f"{pair:10s} "
            f"{watch_entry.direction:5s} "
            f"{watch_entry.confidence:5.1f}% "
            f"→ "
            f"{watch_entry.status}"
        )

        if watch_entry.last_reason:

            print(
                "   ",
                watch_entry.last_reason,
            )

    # --------------------------------------------------------
    # Persistent summary
    # --------------------------------------------------------

    try:

        summary = watcher_summary()

    except Exception as exc:

        logger.error(
            "Could not read watcher summary: %s",
            exc,
            exc_info=True,
        )

        return

    # --------------------------------------------------------
    # Final output
    # --------------------------------------------------------

    print()
    print("=" * 80)
    print("WATCHER SUMMARY")
    print("=" * 80)

    print(
        "New/updated WATCH:",
        watch_count,
    )

    print(
        "New/updated QUALIFIED:",
        qualified_count,
    )

    print(
        "Ignored:",
        ignored_count,
    )

    print(
        "Errors:",
        error_count,
    )

    print()

    print(
        "Persistent WATCH:",
        summary.get(
            "WATCH",
            0,
        ),
    )

    print(
        "Persistent QUALIFIED:",
        summary.get(
            "QUALIFIED",
            0,
        ),
    )

    print(
        "Invalidated:",
        summary.get(
            "INVALIDATED",
            0,
        ),
    )

    print(
        "Total records:",
        summary.get(
            "total",
            0,
        ),
    )

    print()

    print(
        "⚠️ READ-ONLY TEST — "
        "NO MT5 ORDER WAS SENT."
    )

    print("=" * 80)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    asyncio.run(
        main()
    )