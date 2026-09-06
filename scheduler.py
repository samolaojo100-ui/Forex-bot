"""
TrendCraft AI — Scheduler

Pipeline:

    BROAD DISCOVERY
        ↓
    signal analysis
        ↓
    setup watcher
        ↓
    IGNORE / WATCH / QUALIFIED
        ↓
    ExecutionManager
        ↓
    broker validation
        ↓
    risk validation
        ↓
    MT5 order_check()
        ↓
    persistence
        ↓
    Telegram delivery
        ↓
    notification marked sent

WATCH MONITOR:

    WATCH
      ↓
    fresh market data
      ↓
    signal re-evaluation
      ↓
    WATCH → QUALIFIED
      ↓
    ExecutionManager
      ↓
    broker validation
      ↓
    risk validation
      ↓
    MT5 order_check()
      ↓
    persistence
      ↓
    Telegram delivery

OUTCOME MONITOR:

    ACTIVE signal outcome
      ↓
    current market price
      ↓
    theoretical TP / SL evaluation
      ↓
    outcome persistence

IMPORTANT SAFETY:

    This scheduler is DRY-RUN ONLY.

    MT5 order_check() may be called for validation.

    mt5.order_send() is NOT called.

    No live order is submitted by this scheduler.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from telegram.constants import ParseMode
from telegram.ext import Application

from config import (
    ALL_PAIRS,
    CHAT_IDS,
)

from data_fetcher import (
    fetch_multiple_pairs,
)

from db import (
    create_outcome_tracking,
    save_signal,
)

from formatter import (
    format_signal,
)

from outcome_monitor import (
    outcome_monitor_scan,
)

from session_manager import (
    is_weekend,
)

from setup_watcher import (
    STATUS_QUALIFIED,
    update_from_signal,
    can_send_notification,
    mark_notification_sent,
)

from user_settings import (
    get_balance,
)

from watch_monitor import (
    monitor_watched_setups,
)

from signal_engine import (
    analyze_pair,
)

from execution.execution_manager import (
    ExecutionManager,
)


logger = logging.getLogger(__name__)


# ============================================================
# SCHEDULER
# ============================================================

scheduler = AsyncIOScheduler()


# ============================================================
# MARKET-DATA SCAN LOCK
# ============================================================

_market_data_scan_lock = asyncio.Lock()


# ============================================================
# CONFIDENCE
# ============================================================

MIN_CONFIDENCE_TO_SHOW = 70.0

GROUP_MIN_CONFIDENCE = 75.0


# ============================================================
# GROUP
# ============================================================

GROUP_CHAT_ID = "-3884983020"


# ============================================================
# ALWAYS ON
# ============================================================

ALWAYS_ON = [
    "XAU/USD",
    "BTC/USD",
]


# ============================================================
# SESSION MAP
# ============================================================

SESSION_PAIRS = {

    "tokyo": {
        "utc_start": 0,
        "utc_end": 7,
        "pairs": [
            "USD/JPY",
            *ALWAYS_ON,
        ],
        "label": "Tokyo Session",
    },

    "london": {
        "utc_start": 7,
        "utc_end": 12,
        "pairs": [
            "EUR/USD",
            "GBP/USD",
            *ALWAYS_ON,
        ],
        "label": "London Session",
    },

    "overlap": {
        "utc_start": 12,
        "utc_end": 16,
        "pairs": list(
            ALL_PAIRS
        ),
        "label": "London/New York Overlap",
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
        "label": "New York Session",
    },

    "dead": {
        "utc_start": 21,
        "utc_end": 24,
        "pairs": list(
            ALWAYS_ON
        ),
        "label": "After Hours",
    },
}


# ============================================================
# SESSION
# ============================================================

def get_active_session() -> dict:

    hour = datetime.now(
        timezone.utc
    ).hour

    if 0 <= hour < 7:
        return SESSION_PAIRS["tokyo"]

    if 7 <= hour < 12:
        return SESSION_PAIRS["london"]

    if 12 <= hour < 16:
        return SESSION_PAIRS["overlap"]

    if 16 <= hour < 21:
        return SESSION_PAIRS["newyork"]

    return SESSION_PAIRS["dead"]


# ============================================================
# ACTIVE PAIRS
# ============================================================

def get_active_pairs() -> list[str]:

    if is_weekend():

        return list(
            dict.fromkeys(
                ALWAYS_ON
            )
        )

    session = get_active_session()

    return list(
        dict.fromkeys(
            session.get(
                "pairs",
                [],
            )
        )
    )


# ============================================================
# CONFIDENCE FILTER
# ============================================================

def filter_by_confidence(
    signals: list,
    min_conf: float,
) -> list:

    filtered = []

    for signal in signals:

        try:

            confidence = float(
                getattr(
                    signal,
                    "confidence",
                    0,
                )
            )

        except (
            TypeError,
            ValueError,
        ):

            confidence = 0.0

        if confidence >= min_conf:

            filtered.append(
                signal
            )

    return filtered


# ============================================================
# BALANCE
# ============================================================

def _get_scan_balance() -> float:

    fallback_balance = 1000.0

    if not CHAT_IDS:

        return fallback_balance

    try:

        balance = get_balance(
            int(
                CHAT_IDS[0]
            )
        )

        if balance is None:

            return fallback_balance

        balance = float(
            balance
        )

        if balance <= 0:

            return fallback_balance

        return balance

    except Exception as exc:

        logger.warning(
            "Could not load balance: %s. "
            "Using %.2f.",
            exc,
            fallback_balance,
        )

        return fallback_balance


# ============================================================
# EXECUTION CONTEXT
# ============================================================

def _build_execution_context(
    balance: float,
) -> tuple[Any, Any]:
    """
    Build the minimal profile/account context required by
    ExecutionManager.

    The project currently does not have TradingProfile or
    AccountManager objects wired into scheduler.py.

    Therefore this creates lightweight validation objects
    using the existing scheduler balance.

    IMPORTANT:

        This context does NOT enable live trading.

        ExecutionManager remains dry-run only.
    """

    safe_balance = float(
        balance
    )

    if safe_balance <= 0:

        safe_balance = 1000.0

    profile = SimpleNamespace(
        risk_percent=1.0,
        max_drawdown_percent=10.0,
        max_trades_per_day=10,
        can_trade=lambda: (
            True,
            "Scheduler execution profile allows dry-run validation.",
        ),
    )

    account = SimpleNamespace(
        balance=safe_balance,
        equity=safe_balance,
        daily_trades=0,
        can_trade=lambda: (
            True,
            "Scheduler account allows dry-run validation.",
        ),
    )

    return profile, account


# ============================================================
# EXECUTION VALIDATION
# ============================================================

async def validate_signal_for_execution(
    signal: Any,
    balance: float,
) -> tuple[bool, str]:
    """
    Send a QUALIFIED signal through ExecutionManager.

    This performs:

        profile validation
        account validation
        confidence validation
        broker metadata validation
        broker-aware risk sizing
        broker volume normalization
        MT5 order_check()

    It does NOT submit an order.
    """

    if signal is None:

        return (
            False,
            "Cannot validate a None signal.",
        )

    profile, account = (
        _build_execution_context(
            balance
        )
    )

    try:

        manager = ExecutionManager(
            profile=profile,
            account=account,
        )

        approved, message = (
            manager.can_execute(
                signal
            )
        )

        broker_symbol = getattr(
            signal,
            "broker_symbol",
            None,
        )

        safe_lot_size = getattr(
            signal,
            "safe_lot_size",
            None,
        )

        risk_usd = getattr(
            signal,
            "risk_usd",
            None,
        )

        tick_size = getattr(
            signal,
            "tick_size",
            None,
        )

        tick_value = getattr(
            signal,
            "tick_value",
            None,
        )

        volume_min = getattr(
            signal,
            "volume_min",
            None,
        )

        volume_step = getattr(
            signal,
            "volume_step",
            None,
        )

        loss_per_lot = getattr(
            signal,
            "loss_per_lot",
            None,
        )

        logger.info(
            "Execution validation: "
            "%s %s %.1f%% | approved=%s",
            getattr(
                signal,
                "pair",
                "?",
            ),
            getattr(
                signal,
                "direction",
                "?",
            ),
            float(
                getattr(
                    signal,
                    "confidence",
                    0,
                )
            ),
            approved,
        )

        logger.info(
            "Execution broker data: "
            "symbol=%s safe_volume=%s risk_usd=%s "
            "tick_size=%s tick_value=%s "
            "volume_min=%s volume_step=%s "
            "loss_per_lot=%s",
            broker_symbol,
            safe_lot_size,
            risk_usd,
            tick_size,
            tick_value,
            volume_min,
            volume_step,
            loss_per_lot,
        )

        if approved:

            logger.info(
                "DRY-RUN EXECUTION APPROVED: %s",
                getattr(
                    signal,
                    "pair",
                    "?",
                ),
            )

        else:

            logger.info(
                "DRY-RUN EXECUTION BLOCKED: "
                "%s | %s",
                getattr(
                    signal,
                    "pair",
                    "?",
                ),
                message,
            )

        return (
            approved,
            message,
        )

    except Exception as exc:

        logger.exception(
            "ExecutionManager validation failed "
            "for %s: %s",
            getattr(
                signal,
                "pair",
                "?",
            ),
            exc,
        )

        return (
            False,
            f"Execution validation failed: {exc}",
        )


# ============================================================
# ANALYZE ACTIVE PAIRS
# ============================================================

async def analyze_active_pairs(
    data_map: dict,
    balance: float,
) -> list:

    signals = []

    if not data_map:

        return signals

    for pair, tf_data in data_map.items():

        try:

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

                continue

            signals.append(
                signal
            )

            logger.info(
                "Discovery signal: "
                "%s %s | confidence=%s%% | "
                "confluence=%s | MTF=%s | no_trade=%s",
                signal.pair,
                signal.direction,
                signal.confidence,
                getattr(
                    signal,
                    "confluence",
                    "?",
                ),
                getattr(
                    signal,
                    "mtf_aligned",
                    "?",
                ),
                getattr(
                    signal,
                    "no_trade",
                    "?",
                ),
            )

        except Exception as exc:

            logger.exception(
                "Signal analysis failed for %s: %s",
                pair,
                exc,
            )

    signals.sort(
        key=lambda signal: float(
            getattr(
                signal,
                "confidence",
                0,
            )
        ),
        reverse=True,
    )

    return signals


# ============================================================
# PRIVATE DELIVERY
# ============================================================

async def send_private_signals(
    app: Application,
    signals: list,
) -> bool:

    if not signals:

        return True

    private_signals = filter_by_confidence(
        signals,
        MIN_CONFIDENCE_TO_SHOW,
    )

    if not private_signals:

        return True

    if not CHAT_IDS:

        logger.warning(
            "No CHAT_IDS configured."
        )

        return False

    all_successful = True

    for chat_id in CHAT_IDS:

        for index, signal in enumerate(
            private_signals,
            start=1,
        ):

            try:

                message = format_signal(
                    signal,
                    index,
                    len(
                        private_signals
                    ),
                )

                await app.bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode=ParseMode.MARKDOWN,
                )

                logger.info(
                    "Private signal sent: %s -> %s",
                    signal.pair,
                    chat_id,
                )

            except Exception as exc:

                all_successful = False

                logger.exception(
                    "Private delivery failed "
                    "for %s / %s: %s",
                    signal.pair,
                    chat_id,
                    exc,
                )

    return all_successful


# ============================================================
# GROUP DELIVERY
# ============================================================

async def send_group_signals(
    app: Application,
    signals: list,
) -> bool:

    top_group = filter_by_confidence(
        signals,
        GROUP_MIN_CONFIDENCE,
    )

    if not top_group:

        return True

    top_group = top_group[:3]

    all_successful = True

    for index, signal in enumerate(
        top_group,
        start=1,
    ):

        try:

            await app.bot.send_message(
                chat_id=GROUP_CHAT_ID,
                text=format_signal(
                    signal,
                    index,
                    len(
                        top_group
                    ),
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

            logger.info(
                "Group signal sent: %s",
                signal.pair,
            )

        except Exception as exc:

            all_successful = False

            logger.exception(
                "Group delivery failed "
                "for %s: %s",
                signal.pair,
                exc,
            )

    return all_successful


# ============================================================
# QUALIFIED DELIVERY
# ============================================================

async def qualified_notification_callback(
    signal,
    app: Application,
    balance: float | None = None,
) -> bool:
    """
    Validate, persist and deliver a newly QUALIFIED signal.

    ORDER:

        1. ExecutionManager validation
        2. MT5 order_check()
        3. Save signal
        4. Create outcome tracking
        5. Telegram private
        6. Telegram group
        7. Caller marks notification sent

    No live order is submitted.
    """

    if signal is None:

        raise ValueError(
            "Cannot deliver a None signal."
        )

    confidence = float(
        getattr(
            signal,
            "confidence",
            0,
        )
    )

    if confidence < GROUP_MIN_CONFIDENCE:

        raise ValueError(
            "Qualified callback received below "
            f"group threshold: {confidence:.1f}%"
        )

    pair = getattr(
        signal,
        "pair",
        None,
    )

    if not pair:

        raise ValueError(
            "Qualified signal has no pair."
        )

    if balance is None:

        balance = _get_scan_balance()

    logger.info(
        "================================================"
    )

    logger.info(
        "QUALIFIED EXECUTION VALIDATION"
    )

    logger.info(
        "Pair: %s",
        pair,
    )

    logger.info(
        "Direction: %s",
        getattr(
            signal,
            "direction",
            "",
        ),
    )

    logger.info(
        "Confidence: %.1f%%",
        confidence,
    )

    logger.info(
        "================================================"
    )

    # --------------------------------------------------------
    # EXECUTION MANAGER
    # --------------------------------------------------------

    execution_approved, execution_message = (
        await validate_signal_for_execution(
            signal,
            balance,
        )
    )

    if not execution_approved:

        logger.warning(
            "QUALIFIED signal rejected by "
            "ExecutionManager: %s | %s",
            pair,
            execution_message,
        )

        # DO NOT persist or deliver a signal that
        # failed the execution-readiness gate.
        return False

    logger.info(
        "QUALIFIED signal passed ExecutionManager: %s",
        pair,
    )

    # --------------------------------------------------------
    # SAVE SIGNAL
    # --------------------------------------------------------

    signal_id = await save_signal(
        signal
    )

    if signal_id is None:

        raise RuntimeError(
            "Signal persistence failed. "
            f"Telegram delivery cancelled for {pair}."
        )

    logger.info(
        "QUALIFIED signal persisted: "
        "%s -> id=%s",
        pair,
        signal_id,
    )

    # --------------------------------------------------------
    # OUTCOME TRACKING
    # --------------------------------------------------------

    outcome = await create_outcome_tracking(
        signal_id,
        signal,
    )

    if outcome is None:

        raise RuntimeError(
            "Outcome tracking creation failed. "
            f"Telegram delivery cancelled for {pair}."
        )

    logger.info(
        "Outcome tracking created: %s",
        pair,
    )

    # --------------------------------------------------------
    # TELEGRAM PRIVATE
    # --------------------------------------------------------

    private_success = await send_private_signals(
        app,
        [signal],
    )

    if not private_success:

        raise RuntimeError(
            "Private Telegram delivery failed "
            f"for {pair}."
        )

    # --------------------------------------------------------
    # TELEGRAM GROUP
    # --------------------------------------------------------

    group_success = await send_group_signals(
        app,
        [signal],
    )

    if not group_success:

        raise RuntimeError(
            "Group Telegram delivery failed "
            f"for {pair}."
        )

    logger.info(
        "QUALIFIED notification delivery completed: %s",
        pair,
    )

    return True


# ============================================================
# BROAD DISCOVERY
# ============================================================

async def broad_discovery_scan(
    app: Application,
) -> None:

    if _market_data_scan_lock.locked():

        logger.info(
            "Broad discovery skipped because another "
            "market-data scan is currently running."
        )

        return

    async with _market_data_scan_lock:

        try:

            pairs = get_active_pairs()

            if not pairs:

                logger.warning(
                    "Broad discovery: no active pairs."
                )

                return

            if is_weekend():

                session_label = (
                    "Weekend / Always-On"
                )

            else:

                session_label = (
                    get_active_session()
                    .get(
                        "label",
                        "Unknown",
                    )
                )

            logger.info(
                "================================================"
            )

            logger.info(
                "BROAD DISCOVERY SCAN"
            )

            logger.info(
                "UTC: %s",
                datetime.now(
                    timezone.utc
                ).isoformat(),
            )

            logger.info(
                "Session: %s",
                session_label,
            )

            logger.info(
                "Pairs: %s",
                pairs,
            )

            logger.info(
                "================================================"
            )

            # ------------------------------------------------
            # FETCH
            # ------------------------------------------------

            data_map = await fetch_multiple_pairs(
                pairs
            )

            if not data_map:

                logger.warning(
                    "No market data returned."
                )

                return

            # ------------------------------------------------
            # BALANCE
            # ------------------------------------------------

            balance = _get_scan_balance()

            # ------------------------------------------------
            # ANALYSIS
            # ------------------------------------------------

            signals = await analyze_active_pairs(
                data_map,
                balance,
            )

            if not signals:

                logger.info(
                    "No signals produced."
                )

                return

            # ------------------------------------------------
            # WATCHER
            # ------------------------------------------------

            qualified_transitions = []

            for signal in signals:

                setup, previous_status = (
                    update_from_signal(
                        signal
                    )
                )

                if setup is None:

                    continue

                current_status = setup.status

                logger.info(
                    "Watcher update: %s | %s -> %s | %.1f%%",
                    signal.pair,
                    previous_status,
                    current_status,
                    float(
                        getattr(
                            signal,
                            "confidence",
                            0,
                        )
                    ),
                )

                entered_qualified = (
                    current_status == STATUS_QUALIFIED
                    and previous_status != STATUS_QUALIFIED
                )

                if entered_qualified:

                    qualified_transitions.append(
                        signal
                    )

            # ------------------------------------------------
            # NEW QUALIFICATIONS
            # ------------------------------------------------

            execution_ready_count = 0

            for signal in qualified_transitions:

                pair = getattr(
                    signal,
                    "pair",
                    None,
                )

                if not pair:

                    logger.warning(
                        "Skipping QUALIFIED signal "
                        "without pair."
                    )

                    continue

                if not can_send_notification(
                    pair
                ):

                    logger.info(
                        "QUALIFIED notification already "
                        "sent for %s.",
                        pair,
                    )

                    continue

                try:

                    delivered = (
                        await qualified_notification_callback(
                            signal,
                            app,
                            balance=balance,
                        )
                    )

                    if delivered:

                        mark_notification_sent(
                            pair
                        )

                        execution_ready_count += 1

                        logger.info(
                            "QUALIFIED event completed: %s",
                            pair,
                        )

                    else:

                        logger.info(
                            "QUALIFIED signal failed "
                            "execution validation: %s",
                            pair,
                        )

                except Exception:

                    logger.exception(
                        "QUALIFIED event failed: %s",
                        pair,
                    )

            logger.info(
                "Broad discovery complete: "
                "%s analyzed / %s newly qualified / "
                "%s execution-ready.",
                len(signals),
                len(qualified_transitions),
                execution_ready_count,
            )

        except Exception as exc:

            logger.exception(
                "Broad discovery failed: %s",
                exc,
            )


# ============================================================
# WATCH MONITOR
# ============================================================

async def watch_monitor_scan(
    app: Application,
) -> None:

    if _market_data_scan_lock.locked():

        logger.info(
            "WATCH monitor skipped because another "
            "market-data scan is currently running."
        )

        return

    async with _market_data_scan_lock:

        try:

            balance = _get_scan_balance()

            async def callback(
                signal,
            ):

                return await qualified_notification_callback(
                    signal,
                    app,
                    balance=balance,
                )

            newly_qualified = (
                await monitor_watched_setups(
                    balance=balance,
                    notification_callback=callback,
                )
            )

            logger.info(
                "WATCH monitor complete: "
                "%s newly qualified.",
                len(
                    newly_qualified
                ),
            )

        except Exception as exc:

            logger.exception(
                "WATCH monitor failed: %s",
                exc,
            )


# ============================================================
# OUTCOME MONITOR
# ============================================================

async def outcome_monitor_scheduler_scan():

    try:

        await outcome_monitor_scan()

    except Exception as exc:

        logger.exception(
            "Outcome monitor scheduler job failed: %s",
            exc,
        )


# ============================================================
# LEGACY
# ============================================================

async def auto_scan(
    app: Application,
):

    await broad_discovery_scan(
        app
    )


# ============================================================
# START
# ============================================================

async def start_scheduler(
    app: Application,
) -> None:

    scheduler.add_job(
        broad_discovery_scan,
        trigger=IntervalTrigger(
            minutes=30
        ),
        args=[app],
        id="broad_discovery",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    scheduler.add_job(
        watch_monitor_scan,
        trigger=IntervalTrigger(
            minutes=15
        ),
        args=[app],
        id="watch_monitor",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    scheduler.add_job(
        outcome_monitor_scheduler_scan,
        trigger=IntervalTrigger(
            minutes=5
        ),
        id="outcome_monitor",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    if not scheduler.running:

        scheduler.start()

    logger.info(
        "================================================"
    )

    logger.info(
        "TrendGuard scheduler started."
    )

    logger.info(
        "Broad discovery: every 30 minutes."
    )

    logger.info(
        "WATCH monitor: every 15 minutes."
    )

    logger.info(
        "Outcome monitor: every 5 minutes."
    )

    logger.info(
        "Market-data scans: single shared lock."
    )

    logger.info(
        "Execution validation: enabled."
    )

    logger.info(
        "MT5 order_check(): enabled."
    )

    logger.info(
        "MT5 order_send(): DISABLED."
    )

    logger.info(
        "================================================"
    )

    try:

        logger.info(
            "Running initial broad discovery..."
        )

        await broad_discovery_scan(
            app
        )

    except Exception as exc:

        logger.exception(
            "Initial discovery failed: %s",
            exc,
        )


# ============================================================
# STOP
# ============================================================

def stop_scheduler() -> None:

    if scheduler.running:

        scheduler.shutdown(
            wait=False
        )

        logger.info(
            "TrendGuard scheduler stopped."
        )