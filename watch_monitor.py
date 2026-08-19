"""
TrendGuard AI — WATCH Monitor

Pipeline:

    WATCH
      ↓
    signal re-evaluation
      ↓
    >=75% + all strategy gates
      ↓
    QUALIFIED
      ↓
    duplicate/idempotency check
      ↓
    risk engine
      ↓
    actual MT5 margin
      ↓
    MT5 order_check()
      ↓
    MANUAL → Telegram
    AUTOMATIC → future execution adapter

IMPORTANT:

    order_send() is NOT called.

    This monitor only validates and routes signals.

    Manual signals are marked as delivered only after
    successful Telegram delivery.
"""

from __future__ import annotations

import logging
from typing import Any

from broker_adapter import (
    create_mt5_adapter,
)

from data_fetcher import (
    fetch_multiple_pairs,
)

from manual_signal_delivery import (
    broadcast_manual_signal,
)

from qualified_gate import (
    validate_qualified_signal,
)

from setup_watcher import (
    demote_qualified_to_watch,
    get_watched_setups,
    is_signal_delivered,
    mark_signal_delivered,
    remove_setup,
    signal_fingerprint,
    update_from_signal,
    watcher_summary,
)

from signal_engine import (
    analyze_pair,
)

from trading_mode import (
    get_mode_config,
    route_validated_signal,
)


logger = logging.getLogger(
    "watch_monitor"
)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_RISK_PERCENT = 1.0

WATCH_TIMEFRAMES = (
    "15min",
    "1h",
    "4h",
    "1day",
)


# ============================================================
# RESULT HELPERS
# ============================================================

def _empty_result(
    watched: int = 0,
    errors: int = 0,
) -> dict:
    """
    Return a consistent monitor result structure.
    """

    return {
        "watched": watched,
        "updated": 0,
        "qualified": 0,
        "ready": 0,
        "manual_sent": 0,
        "manual_failed": 0,
        "manual_duplicate_skipped": 0,
        "automatic_ready": 0,
        "demoted": 0,
        "invalidated": 0,
        "errors": errors,
        "persistent_watch": 0,
        "persistent_qualified": 0,
        "pending_delivery": 0,
    }


# ============================================================
# WATCH MONITOR
# ============================================================

async def monitor_watched_setups(
    bot: Any,
    balance: float | None = None,
) -> dict:
    """
    Re-evaluate all persistent WATCH setups.

    The monitor is intentionally conservative:

        - None signals are ignored safely.
        - QUALIFIED signals are fingerprinted.
        - Already-delivered fingerprints are not sent again.
        - Safety validation happens before Telegram delivery.
        - Telegram delivery must succeed before the signal is
          persistently marked as delivered.
        - order_send() is never called.
    """

    watched = (
        get_watched_setups()
    )

    # --------------------------------------------------------
    # No watch setups
    # --------------------------------------------------------

    if not watched:

        logger.info(
            "WATCH monitor — "
            "no active WATCH setups"
        )

        result = _empty_result(
            watched=0,
        )

        summary = (
            watcher_summary()
        )

        result[
            "persistent_watch"
        ] = summary.get(
            "WATCH",
            0,
        )

        result[
            "persistent_qualified"
        ] = summary.get(
            "QUALIFIED",
            0,
        )

        result[
            "pending_delivery"
        ] = summary.get(
            "PENDING_DELIVERY",
            0,
        )

        return result

    # ========================================================
    # MT5
    # ========================================================

    adapter = None

    try:

        adapter = (
            create_mt5_adapter()
        )

        if not adapter.connect():

            logger.error(
                "WATCH monitor — "
                "MT5 connection failed"
            )

            result = _empty_result(
                watched=len(watched),
                errors=len(watched),
            )

            result[
                "persistent_watch"
            ] = len(watched)

            return result

        # ----------------------------------------------------
        # Read live account once.
        # ----------------------------------------------------

        try:

            account = (
                adapter.get_account()
            )

        except Exception as exc:

            logger.error(
                "WATCH monitor — "
                "could not read MT5 account: %s",
                exc,
                exc_info=True,
            )

            result = _empty_result(
                watched=len(watched),
                errors=len(watched),
            )

            result[
                "persistent_watch"
            ] = len(watched)

            return result

        # ----------------------------------------------------
        # Use actual connected balance.
        # ----------------------------------------------------

        if balance is None:

            balance = float(
                account.balance
            )

        # ====================================================
        # PAIRS
        # ====================================================

        pairs = list(
            dict.fromkeys(
                entry.pair
                for entry in watched
            )
        )

        logger.info(
            "WATCH monitor — "
            "re-evaluating %s WATCH setup(s) "
            "across %s pair(s)",
            len(watched),
            len(pairs),
        )

        # ====================================================
        # MARKET DATA
        # ====================================================

        try:

            data_map = (
                await fetch_multiple_pairs(
                    pairs,
                    timeframes=WATCH_TIMEFRAMES,
                )
            )

        except Exception as exc:

            logger.error(
                "WATCH monitor fetch failed: %s",
                exc,
                exc_info=True,
            )

            result = _empty_result(
                watched=len(watched),
                errors=len(watched),
            )

            result[
                "persistent_watch"
            ] = len(watched)

            return result

        # ====================================================
        # COUNTERS
        # ====================================================

        updated = 0
        qualified = 0
        ready = 0

        manual_sent = 0
        manual_failed = 0
        manual_duplicate_skipped = 0

        automatic_ready = 0

        demoted = 0
        invalidated = 0
        errors = 0

        # ====================================================
        # LOOP
        # ====================================================

        for watched_entry in watched:

            pair = (
                watched_entry.pair
            )

            old_direction = (
                watched_entry.direction
            )

            pair_data = (
                data_map.get(pair)
            )

            if not pair_data:

                errors += 1

                logger.warning(
                    "WATCH monitor — "
                    "no complete data for %s",
                    pair,
                )

                continue

            # ------------------------------------------------
            # Analyze
            # ------------------------------------------------

            try:

                signal = await analyze_pair(
                    pair,
                    pair_data,
                    balance,
                )

            except Exception as exc:

                errors += 1

                logger.error(
                    "WATCH monitor analysis "
                    "error %s: %s",
                    pair,
                    exc,
                    exc_info=True,
                )

                continue

            # ------------------------------------------------
            # Explicit None guard.
            #
            # analyze_pair() is allowed to return None.
            # Never attempt getattr() or update_from_signal()
            # on a missing signal.
            # ------------------------------------------------

            if signal is None:

                errors += 1

                logger.warning(
                    "WATCH monitor — "
                    "analyze_pair returned None for %s",
                    pair,
                )

                continue

            new_direction = str(
                getattr(
                    signal,
                    "direction",
                    "",
                )
                or ""
            ).strip().upper()

            # ------------------------------------------------
            # Direction reversal
            # ------------------------------------------------

            if (
                new_direction
                and
                new_direction
                != old_direction
            ):

                remove_setup(
                    pair,
                    old_direction,
                    (
                        "Direction changed "
                        "during WATCH monitoring."
                    ),
                )

                invalidated += 1

                logger.info(
                    "WATCH invalidated — "
                    "%s %s -> %s",
                    pair,
                    old_direction,
                    new_direction,
                )

                continue

            # ------------------------------------------------
            # Missing direction
            # ------------------------------------------------

            if not new_direction:

                errors += 1

                logger.warning(
                    "WATCH monitor — "
                    "signal returned without direction "
                    "for %s",
                    pair,
                )

                continue

            # ------------------------------------------------
            # Update watcher
            # ------------------------------------------------

            entry = (
                update_from_signal(
                    signal
                )
            )

            if entry is None:

                invalidated += 1

                logger.info(
                    "WATCH invalidated — "
                    "%s %s no longer qualifies",
                    pair,
                    new_direction
                    or old_direction,
                )

                continue

            updated += 1

            logger.info(
                "WATCH monitor — "
                "%s %s %.0f%% -> %s",
                entry.pair,
                entry.direction,
                entry.confidence,
                entry.status,
            )

            if entry.last_reason:

                logger.info(
                    "WATCH reason — "
                    "%s: %s",
                    pair,
                    entry.last_reason,
                )

            # ------------------------------------------------
            # Still WATCH
            # ------------------------------------------------

            if entry.status != "QUALIFIED":

                continue

            # =================================================
            # QUALIFIED
            # =================================================

            qualified += 1

            logger.info(
                "QUALIFIED setup detected — "
                "%s %s %.0f%%",
                pair,
                entry.direction,
                entry.confidence,
            )

            # =================================================
            # SIGNAL FINGERPRINT
            # =================================================

            try:

                fingerprint = (
                    signal_fingerprint(
                        signal
                    )
                )

            except Exception as exc:

                errors += 1

                logger.error(
                    "Could not fingerprint "
                    "qualified signal %s: %s",
                    pair,
                    exc,
                    exc_info=True,
                )

                continue

            # ------------------------------------------------
            # Persistent fingerprint sanity check.
            #
            # update_from_signal() should already have stored
            # this fingerprint as the active qualification.
            # ------------------------------------------------

            if (
                entry.qualified_fingerprint
                and
                entry.qualified_fingerprint
                != fingerprint
            ):

                logger.warning(
                    "Qualified fingerprint mismatch "
                    "for %s. "
                    "Using the freshly analyzed signal "
                    "fingerprint.",
                    pair,
                )

            # =================================================
            # IDEMPOTENCY CHECK
            # =================================================

            if is_signal_delivered(
                pair=entry.pair,
                direction=entry.direction,
                fingerprint=fingerprint,
            ):

                manual_duplicate_skipped += 1

                logger.info(
                    "QUALIFIED delivery skipped — "
                    "%s %s fingerprint already delivered.",
                    pair,
                    entry.direction,
                )

                continue

            # =================================================
            # SAFETY GATE
            # =================================================

            try:

                gate = (
                    validate_qualified_signal(
                        signal=signal,
                        adapter=adapter,
                        balance=balance,
                        account_currency=(
                            getattr(
                                account,
                                "currency",
                                "",
                            )
                            or ""
                        ),
                        risk_percent=(
                            DEFAULT_RISK_PERCENT
                        ),
                    )
                )

            except Exception as exc:

                errors += 1

                logger.error(
                    "Qualified safety gate error "
                    "%s: %s",
                    pair,
                    exc,
                    exc_info=True,
                )

                continue

            # =================================================
            # SAFETY PASSED
            # =================================================

            if gate.passed:

                ready += 1

                logger.info(
                    "QUALIFIED + SAFETY PASSED — "
                    "%s %s %.0f%% "
                    "qty=%.6f "
                    "margin=%.2f",
                    pair,
                    entry.direction,
                    entry.confidence,
                    gate.quantity,
                    gate.estimated_margin,
                )

                logger.info(
                    "MT5 order_check PASSED — %s",
                    pair,
                )

                # ------------------------------------------------
                # Trading mode routing
                # ------------------------------------------------

                try:

                    route = (
                        route_validated_signal(
                            signal,
                            gate,
                        )
                    )

                except Exception as exc:

                    errors += 1

                    logger.error(
                        "Trading mode routing failed "
                        "%s: %s",
                        pair,
                        exc,
                        exc_info=True,
                    )

                    continue

                # ------------------------------------------------
                # Read mode configuration.
                #
                # Keep this call because existing project code
                # may use it for logging/configuration, but the
                # routing action remains authoritative.
                # ------------------------------------------------

                try:

                    config = (
                        get_mode_config()
                    )

                    logger.debug(
                        "Trading mode config loaded: %r",
                        config,
                    )

                except Exception as exc:

                    errors += 1

                    logger.error(
                        "Could not read trading mode config "
                        "%s: %s",
                        pair,
                        exc,
                        exc_info=True,
                    )

                    continue

                # =================================================
                # MANUAL
                # =================================================

                if route.get(
                    "action"
                ) == "SEND_SIGNAL":

                    if bot is None:

                        manual_failed += 1

                        logger.error(
                            "Manual mode requires "
                            "a Telegram bot instance."
                        )

                        continue

                    # ------------------------------------------------
                    # Final idempotency check immediately before
                    # delivery.
                    #
                    # This protects against state changes between
                    # the earlier qualification check and delivery.
                    # ------------------------------------------------

                    if is_signal_delivered(
                        pair=entry.pair,
                        direction=entry.direction,
                        fingerprint=fingerprint,
                    ):

                        manual_duplicate_skipped += 1

                        logger.info(
                            "Manual delivery skipped at final "
                            "idempotency check — "
                            "%s %s.",
                            pair,
                            entry.direction,
                        )

                        continue

                    try:

                        delivery = (
                            await broadcast_manual_signal(
                                bot=bot,
                                signal=signal,
                                safety_result=gate,
                            )
                        )

                    except Exception as exc:

                        manual_failed += 1

                        logger.error(
                            "Manual delivery failed "
                            "%s: %s",
                            pair,
                            exc,
                            exc_info=True,
                        )

                        # IMPORTANT:
                        #
                        # Do NOT mark the signal as delivered.
                        #
                        # Telegram delivery failed, therefore
                        # the system must be allowed to retry it.
                        continue

                    if not isinstance(
                        delivery,
                        dict,
                    ):

                        manual_failed += 1

                        logger.error(
                            "Manual delivery returned "
                            "an invalid response for %s: %r",
                            pair,
                            delivery,
                        )

                        continue

                    sent = int(
                        delivery.get(
                            "sent",
                            0,
                        )
                        or 0
                    )

                    failed = int(
                        delivery.get(
                            "failed",
                            0,
                        )
                        or 0
                    )

                    manual_sent += sent

                    manual_failed += failed

                    # ------------------------------------------------
                    # IMPORTANT:
                    #
                    # Only mark the signal as delivered when the
                    # entire broadcast reports zero failures.
                    #
                    # If some recipients failed, we leave the
                    # fingerprint pending so delivery can be retried.
                    # ------------------------------------------------

                    if (
                        sent > 0
                        and failed == 0
                    ):

                        marked = (
                            mark_signal_delivered(
                                pair=entry.pair,
                                direction=entry.direction,
                                fingerprint=fingerprint,
                            )
                        )

                        if marked:

                            logger.info(
                                "Manual signal delivery "
                                "confirmed and persisted — "
                                "%s %s fingerprint=%s",
                                pair,
                                entry.direction,
                                fingerprint[:12],
                            )

                        else:

                            errors += 1

                            logger.error(
                                "Telegram delivery succeeded "
                                "but delivery state could not "
                                "be persisted — %s %s",
                                pair,
                                entry.direction,
                            )

                    elif sent > 0 and failed > 0:

                        logger.warning(
                            "Partial Telegram delivery — "
                            "%s %s sent=%s failed=%s. "
                            "Signal remains pending.",
                            pair,
                            entry.direction,
                            sent,
                            failed,
                        )

                    else:

                        logger.warning(
                            "Telegram delivery produced "
                            "no successful sends — "
                            "%s %s. Signal remains pending.",
                            pair,
                            entry.direction,
                        )

                # =================================================
                # AUTOMATIC
                # =================================================

                elif (
                    route.get(
                        "action"
                    )
                    == "READY_FOR_EXECUTION"
                ):

                    automatic_ready += 1

                    logger.warning(
                        "AUTOMATIC mode selected "
                        "for %s, but execution "
                        "is still disabled.",
                        pair,
                    )

                    # IMPORTANT:
                    #
                    # NO order_send()
                    #
                    # This is only a handoff point
                    # for the future execution adapter.

                    logger.info(
                        "Automatic execution handoff "
                        "prepared for %s.",
                        pair,
                    )

                # =================================================
                # UNKNOWN ROUTE
                # =================================================

                else:

                    logger.warning(
                        "Unexpected routing action "
                        "%r for %s",
                        route.get(
                            "action"
                        ),
                        pair,
                    )

                continue

            # =================================================
            # SAFETY FAILED
            # =================================================

            demoted += 1

            reason = (
                "Qualified signal failed safety gate: "
                f"{gate.reason}"
            )

            demote_qualified_to_watch(
                pair,
                entry.direction,
                reason,
            )

            logger.warning(
                "QUALIFIED setup demoted "
                "to WATCH — %s: %s",
                pair,
                gate.reason,
            )

        # ====================================================
        # SUMMARY
        # ====================================================

        summary = (
            watcher_summary()
        )

        result = {
            "watched": len(watched),
            "updated": updated,
            "qualified": qualified,
            "ready": ready,
            "manual_sent": manual_sent,
            "manual_failed": manual_failed,
            "manual_duplicate_skipped": (
                manual_duplicate_skipped
            ),
            "automatic_ready": automatic_ready,
            "demoted": demoted,
            "invalidated": invalidated,
            "errors": errors,
            "persistent_watch": summary.get(
                "WATCH",
                0,
            ),
            "persistent_qualified": summary.get(
                "QUALIFIED",
                0,
            ),
            "pending_delivery": summary.get(
                "PENDING_DELIVERY",
                0,
            ),
        }

        logger.info(
            "WATCH monitor complete — "
            "watched=%s updated=%s "
            "qualified=%s ready=%s "
            "manual_sent=%s manual_failed=%s "
            "duplicates_skipped=%s "
            "automatic_ready=%s "
            "demoted=%s invalidated=%s "
            "errors=%s pending=%s",
            result["watched"],
            result["updated"],
            result["qualified"],
            result["ready"],
            result["manual_sent"],
            result["manual_failed"],
            result["manual_duplicate_skipped"],
            result["automatic_ready"],
            result["demoted"],
            result["invalidated"],
            result["errors"],
            result["pending_delivery"],
        )

        return result

    finally:

        if adapter is not None:

            try:

                adapter.disconnect()

            except Exception:

                logger.debug(
                    "MT5 adapter disconnect failed.",
                    exc_info=True,
                )


# ============================================================
# MAIN
# ============================================================

async def main():

    result = await monitor_watched_setups(
        bot=None,
    )

    print()
    print("=" * 70)
    print("WATCH → MANUAL SAFETY RESULT")
    print("=" * 70)

    for key, value in result.items():

        print(
            f"{key}: {value}"
        )

    print()
    print(
        "NO MT5 ORDER WAS SENT."
    )

    print("=" * 70)


if __name__ == "__main__":

    import asyncio

    asyncio.run(
        main()
    )