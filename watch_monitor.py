"""
TrendCraft AI — WATCH Monitor

Pipeline:

    WATCH
      ↓
    fresh market data
      ↓
    signal re-evaluation
      ↓
    WATCH → QUALIFIED
      ↓
    execution validation callback
      ↓
    notification only if callback succeeds

IMPORTANT:
    This module DOES NOT execute trades.

It only:

1. Re-evaluates WATCH setups.
2. Detects WATCH → QUALIFIED transitions.
3. Prevents duplicate qualification notifications.
4. Honors the result of the notification callback.
"""

from __future__ import annotations

import logging
from typing import Awaitable, Callable, Optional

from data_fetcher import fetch_multiple_pairs
from signal_engine import analyze_pair

from setup_watcher import (
    STATUS_QUALIFIED,
    get_watched_setups,
    update_from_signal,
    can_send_notification,
    mark_notification_sent,
    cleanup_expired_setups,
)


logger = logging.getLogger(__name__)


# ============================================================
# TYPE DEFINITIONS
# ============================================================

NotificationCallback = Callable[
    [object],
    Awaitable[bool],
]


# ============================================================
# GET WATCHED PAIRS
# ============================================================

def get_watched_pairs() -> list[str]:
    """
    Return unique pairs currently in WATCH status.
    """

    setups = get_watched_setups()

    pairs = []

    for setup in setups:

        pair = getattr(
            setup,
            "pair",
            None,
        )

        if pair:

            pairs.append(
                str(pair)
            )

    return list(
        dict.fromkeys(pairs)
    )


# ============================================================
# ANALYZE ONE SETUP
# ============================================================

async def analyze_watched_setup(
    setup,
    tf_data: dict,
    balance: float,
):
    """
    Re-evaluate one WATCH setup using fresh market data.
    """

    pair = getattr(
        setup,
        "pair",
        None,
    )

    if not pair:
        return None

    if not tf_data:
        return None

    try:

        logger.info(
            "Re-evaluating WATCH setup: %s",
            pair,
        )

        signal = await analyze_pair(
            pair,
            tf_data,
            balance,
        )

        if signal is None:

            logger.warning(
                "Analysis returned None for %s.",
                pair,
            )

            return None

        return signal

    except Exception as exc:

        logger.exception(
            "WATCH analysis failed for %s: %s",
            pair,
            exc,
        )

        return None


# ============================================================
# MONITOR WATCHED SETUPS
# ============================================================

async def monitor_watched_setups(
    balance: float,
    notification_callback: Optional[
        NotificationCallback
    ] = None,
) -> list[object]:
    """
    Re-evaluate all WATCH setups.

    A setup is considered successfully notified only when
    notification_callback returns True.

    If the callback returns False, the setup remains
    eligible for another validation attempt.
    """

    cleanup_expired_setups()

    watched_setups = get_watched_setups()

    newly_qualified = []

    if not watched_setups:

        logger.info(
            "WATCH monitor: no active setups."
        )

        return newly_qualified

    pairs = [
        setup.pair
        for setup in watched_setups
        if getattr(
            setup,
            "pair",
            None,
        )
    ]

    pairs = list(
        dict.fromkeys(pairs)
    )

    if not pairs:

        logger.info(
            "WATCH monitor: no valid pairs."
        )

        return newly_qualified

    logger.info(
        "WATCH monitor checking %s setup(s): %s",
        len(pairs),
        pairs,
    )

    # --------------------------------------------------------
    # ONE BATCH FETCH
    # --------------------------------------------------------

    data_map = await fetch_multiple_pairs(
        pairs
    )

    if not data_map:

        logger.warning(
            "WATCH monitor: no market data returned."
        )

        return newly_qualified

    # --------------------------------------------------------
    # RE-EVALUATE
    # --------------------------------------------------------

    for setup in watched_setups:

        pair = getattr(
            setup,
            "pair",
            "UNKNOWN",
        )

        tf_data = data_map.get(
            pair
        )

        if not tf_data:

            logger.warning(
                "No timeframe data for WATCH pair %s.",
                pair,
            )

            continue

        signal = await analyze_watched_setup(
            setup,
            tf_data,
            balance,
        )

        if signal is None:
            continue

        updated_setup, previous_status = (
            update_from_signal(
                signal
            )
        )

        if updated_setup is None:
            continue

        current_status = (
            updated_setup.status
        )

        logger.info(
            "%s status: %s → %s | confidence=%s%%",
            pair,
            previous_status,
            current_status,
            getattr(
                signal,
                "confidence",
                0,
            ),
        )

        # ----------------------------------------------------
        # WATCH → QUALIFIED
        # ----------------------------------------------------

        entered_qualified = (
            current_status == STATUS_QUALIFIED
            and previous_status != STATUS_QUALIFIED
        )

        if not entered_qualified:
            continue

        logger.info(
            "🎯 %s entered QUALIFIED status.",
            pair,
        )

        newly_qualified.append(
            signal
        )

        # ----------------------------------------------------
        # DUPLICATE PROTECTION
        # ----------------------------------------------------

        if not can_send_notification(
            pair
        ):

            logger.info(
                "Notification already sent for %s.",
                pair,
            )

            continue

        # ----------------------------------------------------
        # CALLBACK AVAILABILITY
        # ----------------------------------------------------

        if notification_callback is None:

            logger.info(
                "No notification callback configured "
                "for %s.",
                pair,
            )

            continue

        # ----------------------------------------------------
        # CALLBACK
        # ----------------------------------------------------
        #
        # IMPORTANT:
        #
        # The callback is expected to return:
        #
        #     True
        #
        # only when the downstream validation/notification
        # pipeline succeeded.
        #
        # A False result means:
        #
        #     do NOT mark notification_sent.
        #
        # This is important because the scheduler's
        # ExecutionManager may reject the signal.
        # ----------------------------------------------------

        try:

            callback_result = (
                await notification_callback(
                    signal
                )
            )

            if callback_result is True:

                mark_notification_sent(
                    pair
                )

                logger.info(
                    "Notification successfully "
                    "processed for %s.",
                    pair,
                )

            else:

                logger.warning(
                    "Notification callback rejected "
                    "%s; notification_sent remains False.",
                    pair,
                )

        except Exception as exc:

            logger.exception(
                "Notification failed for %s: %s",
                pair,
                exc,
            )

    return newly_qualified


# ============================================================
# COMPATIBILITY ALIAS
# ============================================================

async def monitor_watched_setups_once(
    balance: float,
    notification_callback: Optional[
        NotificationCallback
    ] = None,
) -> list[object]:

    return await monitor_watched_setups(
        balance=balance,
        notification_callback=notification_callback,
    )