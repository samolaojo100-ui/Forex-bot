"""
TrendGuard AI — Scheduler

Architecture
------------

Broad discovery:
    every 30 minutes
    ↓
    scan active market pairs
    ↓
    update persistent WATCH/QUALIFIED state

WATCH monitor:
    every 15 minutes
    ↓
    re-evaluate existing WATCH setups
    ↓
    75%+ + strategy gates
    ↓
    account risk
    ↓
    actual MT5 margin
    ↓
    MT5 order_check()
    ↓
    MANUAL → Telegram delivery
    AUTOMATIC → future execution adapter

Outcome monitor:
    every 5 minutes

IMPORTANT
---------
This scheduler does NOT call order_send().
Automatic broker execution remains disabled.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from telegram.ext import Application

from config import (
    ALL_PAIRS,
    CRYPTO_PAIRS,
)

from data_fetcher import (
    fetch_multiple_pairs,
)

from outcome_monitor import (
    monitor_open_signals,
)

from session_manager import (
    is_weekend,
)

from setup_watcher import (
    update_from_signal,
    watcher_summary,
)

from signal_engine import (
    scan_pairs,
)

from watch_monitor import (
    monitor_watched_setups,
)


logger = logging.getLogger(
    "scheduler"
)


# ============================================================
# SCHEDULER
# ============================================================

scheduler = AsyncIOScheduler()


# ============================================================
# SIGNAL THRESHOLDS
# ============================================================

WATCH_MIN_CONFIDENCE = 60.0

QUALIFIED_CONFIDENCE = 75.0


# ============================================================
# ALWAYS-ON MARKETS
# ============================================================

ALWAYS_ON = [
    "XAU/USD",
    "BTC/USD",
    "ETH/USD",
    "SOL/USD",
]


# ============================================================
# SESSION CONFIG
# ============================================================

SESSION_PAIRS = {

    "tokyo": {
        "utc_start": 0,
        "utc_end": 7,
        "pairs": [
            "USD/JPY",
            *ALWAYS_ON,
        ],
        "label": "🗼 Tokyo Session",
    },

    "london": {
        "utc_start": 7,
        "utc_end": 12,
        "pairs": [
            "EUR/USD",
            "GBP/USD",
            *ALWAYS_ON,
        ],
        "label": "🇬🇧 London Session",
    },

    "overlap": {
        "utc_start": 12,
        "utc_end": 16,
        "pairs": ALL_PAIRS,
        "label": "⚡ London/NY Overlap",
    },

    "newyork": {
        "utc_start": 16,
        "utc_end": 21,
        "pairs": [
            "EUR/USD",
            "GBP/USD",
            "USD/JPY",
            *ALWAYS_ON,
        ],
        "label": "🗽 New York Session",
    },

    "dead": {
        "utc_start": 21,
        "utc_end": 24,
        "pairs": ALWAYS_ON,
        "label": "🌙 After Hours",
    },
}


# ============================================================
# ACTIVE SESSION
# ============================================================

def get_active_session() -> dict:
    """
    Determine the current UTC session.
    """

    hour = datetime.now(
        timezone.utc
    ).hour

    if 12 <= hour < 16:

        return SESSION_PAIRS[
            "overlap"
        ]

    if 0 <= hour < 7:

        return SESSION_PAIRS[
            "tokyo"
        ]

    if 7 <= hour < 12:

        return SESSION_PAIRS[
            "london"
        ]

    if 16 <= hour < 21:

        return SESSION_PAIRS[
            "newyork"
        ]

    return SESSION_PAIRS[
        "dead"
    ]


# ============================================================
# BROAD DISCOVERY SCAN
# ============================================================

async def auto_scan(
    app: Application,
):
    """
    Broad market discovery.

    This job does NOT directly publish a trade.

    It discovers setups and stores them as:
        IGNORE
        WATCH
        QUALIFIED

    The WATCH monitor owns the actual qualification/risk/
    MT5 validation/manual-delivery pipeline.
    """

    # --------------------------------------------------------
    # Determine session
    # --------------------------------------------------------

    try:

        if is_weekend():

            session = {
                "pairs": ALWAYS_ON,
                "label": (
                    "🌐 Weekend — "
                    "Gold & Crypto"
                ),
            }

        else:

            session = (
                get_active_session()
            )

    except Exception as exc:

        logger.error(
            "Could not determine "
            "trading session: %s",
            exc,
            exc_info=True,
        )

        return

    pairs = session[
        "pairs"
    ]

    label = session[
        "label"
    ]

    logger.info(
        "🔄 Broad discovery scan — "
        "%s — %s pairs",
        label,
        len(pairs),
    )

    # --------------------------------------------------------
    # Fetch
    # --------------------------------------------------------

    try:

        data_map = (
            await fetch_multiple_pairs(
                pairs
            )
        )

    except Exception as exc:

        logger.error(
            "Broad scan fetch failed: %s",
            exc,
            exc_info=True,
        )

        return

    if not data_map:

        logger.info(
            "Broad scan — "
            "no market data returned"
        )

        return

    # --------------------------------------------------------
    # The current broker/demo account is the account-aware
    # balance used for discovery during this development phase.
    #
    # The future multi-user architecture will give each user
    # their own account/risk profile.
    # --------------------------------------------------------

    try:

        from broker_adapter import (
            create_mt5_adapter,
        )

        adapter = (
            create_mt5_adapter()
        )

        if not adapter.connect():

            logger.error(
                "Broad scan — "
                "could not connect to MT5."
            )

            return

        try:

            account = (
                adapter.get_account()
            )

            balance = float(
                account.balance
            )

        finally:

            adapter.disconnect()

    except Exception as exc:

        logger.error(
            "Could not read account "
            "balance for discovery: %s",
            exc,
            exc_info=True,
        )

        return

    # --------------------------------------------------------
    # Generate signals
    # --------------------------------------------------------

    try:

        signals = await scan_pairs(
            data_map,
            balance,
        )

    except Exception as exc:

        logger.error(
            "Signal engine failed during "
            "broad scan: %s",
            exc,
            exc_info=True,
        )

        return

    logger.info(
        "Broad scan returned %s signal(s)",
        len(signals),
    )

    # --------------------------------------------------------
    # Update persistent watcher
    # --------------------------------------------------------

    watch_count = 0
    qualified_count = 0
    ignored_count = 0
    error_count = 0

    for signal in signals:

        try:

            entry = (
                update_from_signal(
                    signal
                )
            )

            if entry is None:

                ignored_count += 1

                continue

            if entry.status == "WATCH":

                watch_count += 1

            elif (
                entry.status
                == "QUALIFIED"
            ):

                qualified_count += 1

            logger.info(
                "Discovery result — "
                "%s %s %.0f%% -> %s",
                entry.pair,
                entry.direction,
                entry.confidence,
                entry.status,
            )

        except Exception as exc:

            error_count += 1

            logger.error(
                "Watcher update failed for %s: %s",
                getattr(
                    signal,
                    "pair",
                    "UNKNOWN",
                ),
                exc,
                exc_info=True,
            )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    summary = (
        watcher_summary()
    )

    logger.info(
        "📋 Broad discovery summary — "
        "WATCH=%s QUALIFIED=%s "
        "IGNORED=%s ERRORS=%s "
        "persistent_watch=%s "
        "persistent_qualified=%s",
        watch_count,
        qualified_count,
        ignored_count,
        error_count,
        summary.get(
            "WATCH",
            0,
        ),
        summary.get(
            "QUALIFIED",
            0,
        ),
    )


# ============================================================
# WATCH MONITOR
# ============================================================

async def scheduled_watch_monitor(
    app: Application,
):
    """
    Re-evaluate active WATCH setups.

    IMPORTANT:
        Pass app.bot so MANUAL mode can send validated
        Telegram signals to approved users.
    """

    try:

        result = (
            await monitor_watched_setups(
                bot=app.bot,
            )
        )

        logger.info(
            "👀 WATCH monitor — "
            "watched=%s updated=%s "
            "qualified=%s ready=%s "
            "manual_sent=%s manual_failed=%s "
            "automatic_ready=%s "
            "demoted=%s invalidated=%s "
            "errors=%s",
            result.get(
                "watched",
                0,
            ),
            result.get(
                "updated",
                0,
            ),
            result.get(
                "qualified",
                0,
            ),
            result.get(
                "ready",
                0,
            ),
            result.get(
                "manual_sent",
                0,
            ),
            result.get(
                "manual_failed",
                0,
            ),
            result.get(
                "automatic_ready",
                0,
            ),
            result.get(
                "demoted",
                0,
            ),
            result.get(
                "invalidated",
                0,
            ),
            result.get(
                "errors",
                0,
            ),
        )

    except Exception as exc:

        logger.error(
            "WATCH monitor job failed: %s",
            exc,
            exc_info=True,
        )


# ============================================================
# OUTCOME MONITOR
# ============================================================

async def auto_monitor_outcomes():
    """
    Check currently OPEN signal outcomes.

    This remains independent from the WATCH system.
    """

    try:

        summary = (
            await monitor_open_signals()
        )

        logger.info(
            "📊 Outcome monitor — "
            "checked=%s TP1=%s TP2=%s TP3=%s "
            "SL=%s ambiguous=%s "
            "unchanged=%s errors=%s",
            summary.get(
                "checked",
                0,
            ),
            summary.get(
                "tp1",
                0,
            ),
            summary.get(
                "tp2",
                0,
            ),
            summary.get(
                "tp3",
                0,
            ),
            summary.get(
                "sl",
                0,
            ),
            summary.get(
                "ambiguous",
                0,
            ),
            summary.get(
                "unchanged",
                0,
            ),
            summary.get(
                "errors",
                0,
            ),
        )

    except Exception as exc:

        logger.error(
            "Outcome monitor failed: %s",
            exc,
            exc_info=True,
        )


# ============================================================
# START SCHEDULER
# ============================================================

async def start_scheduler(
    app: Application,
):
    """
    Start the three-speed scheduler:

        Broad discovery:
            every 30 minutes

        WATCH monitor:
            every 15 minutes

        Outcome monitor:
            every 5 minutes

    No automatic broker execution is enabled.
    """

    # --------------------------------------------------------
    # Remove old definitions
    # --------------------------------------------------------

    existing_jobs = (
        scheduler.get_jobs()
    )

    for job in existing_jobs:

        if job.id in (
            "auto_scan",
            "watch_monitor",
            "auto_monitor_outcomes",
        ):

            try:

                scheduler.remove_job(
                    job.id
                )

            except Exception:
                pass

    # ========================================================
    # BROAD DISCOVERY
    # ========================================================

    scheduler.add_job(
        auto_scan,
        trigger=IntervalTrigger(
            minutes=30
        ),
        args=[app],
        id="auto_scan",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )

    # ========================================================
    # WATCH MONITOR
    # ========================================================

    scheduler.add_job(
        scheduled_watch_monitor,
        trigger=IntervalTrigger(
            minutes=15
        ),
        args=[app],
        id="watch_monitor",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
    )

    # ========================================================
    # OUTCOME MONITOR
    # ========================================================

    scheduler.add_job(
        auto_monitor_outcomes,
        trigger=IntervalTrigger(
            minutes=5
        ),
        id="auto_monitor_outcomes",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=120,
    )

    # ========================================================
    # START
    # ========================================================

    if not scheduler.running:

        scheduler.start()

    logger.info(
        "✅ Scheduler started — "
        "broad discovery every 30 min; "
        "WATCH monitor every 15 min; "
        "outcome monitor every 5 min; "
        "publish only validated NEW 75%%+ setups"
    )