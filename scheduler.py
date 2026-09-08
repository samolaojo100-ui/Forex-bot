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
    ExecutionManager (group/display sizing, using scan balance)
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
        ↓
    OWNER EXECUTION DECISION  <-- new
        ↓
    automated live order  OR  manual Telegram approval prompt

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
      ↓
    OWNER EXECUTION DECISION

OUTCOME MONITOR:

    ACTIVE signal outcome
      ↓
    current market price
      ↓
    theoretical TP / SL evaluation
      ↓
    outcome persistence

============================================================
IMPORTANT SAFETY
============================================================

The group/display execution validation in this file (via
validate_signal_for_execution) is DRY-RUN ONLY -- it exists to
compute sizing shown in the broadcast Telegram message and never
calls mt5.order_send().

The ONLY path in this file that can result in a real live order is
the "OWNER EXECUTION DECISION" step at the end of
qualified_notification_callback, and it only ever acts for
config.OWNER_CHAT_ID -- see execution/decision_engine.py for why
only one account can ever be traded live under this architecture.
That step re-runs can_execute() using the OWNER's own saved balance
(not the group scan balance) before any live order is even
considered, since sizing must reflect the account actually being
risked.

If the owner has automation ON, a live order is placed automatically
(subject to the 68% global confidence floor and the daily tier
limit). If automation is OFF, a manual approval prompt with
Approve/Skip buttons is sent to the owner instead, and nothing is
executed until they tap Approve.
============================================================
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
    OWNER_CHAT_ID,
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

from execution.decision_engine import (
    decide_and_execute,
)

from pending_approvals import (
    add_pending_approval,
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
    """
    Balance used for the group/display dry-run sizing shown in the
    broadcast Telegram message. This is NOT necessarily the account
    owner's balance -- see _get_owner_balance() for that.
    """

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


def _get_owner_balance() -> float | None:
    """
    Balance for the account owner specifically. Returns None if the
    owner has not set one, since we should never guess a balance for
    sizing a REAL live order.
    """

    try:

        balance = get_balance(
            int(OWNER_CHAT_ID)
        )

    except Exception as exc:

        logger.warning(
            "Could not load owner balance: %s",
            exc,
        )

        return None

    if balance is None:

        return None

    try:

        balance = float(balance)

    except (TypeError, ValueError):

        return None

    if balance <= 0:

        return None

    return balance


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
    using the given balance.

    IMPORTANT:

        Building this context does NOT by itself enable live
        trading. ExecutionManager.can_execute() remains dry-run
        only regardless of which balance is used here. Only
        execution/decision_engine.py ever flips
        ExecutionManager.order_send_enabled and calls
        execute_trade().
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
# EXECUTION VALIDATION  (GROUP / DISPLAY SIZING)
# ============================================================

async def validate_signal_for_execution(
    signal: Any,
    balance: float,
) -> tuple[bool, str]:
    """
    Send a QUALIFIED signal through ExecutionManager using the group
    scan balance, for display/logging purposes.

    This performs:

        profile validation
        account validation
        confidence validation
        broker metadata validation
        broker-aware risk sizing
        broker volume normalization
        MT5 order_check()

    It does NOT submit an order. The owner-specific, potentially
    live-executing pass happens separately in
    qualified_notification_callback via prepare_owner_execution().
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
# OWNER EXECUTION PREPARATION
# ============================================================

async def prepare_owner_execution(
    signal: Any,
) -> tuple[bool, str, ExecutionManager | None, float | None]:
    """
    Re-run can_execute() for `signal` using the OWNER's own saved
    balance, so any resulting live order is sized against the
    account that will actually be risked.

    This intentionally OVERWRITES signal.mt5_validation /
    signal.safe_lot_size (previously set by
    validate_signal_for_execution using the group scan balance) with
    owner-balance-based values, since those are the values that must
    match if a live order is about to be placed.

    Returns (approved, message, manager, owner_balance). manager is
    None if the owner has no balance set or validation raised.
    """

    owner_balance = _get_owner_balance()

    if owner_balance is None:

        return (
            False,
            (
                "Account owner has not set a trading balance "
                "(/setbalance). Skipping live-execution "
                "consideration for this signal."
            ),
            None,
            None,
        )

    profile, account = _build_execution_context(
        owner_balance
    )

    manager = ExecutionManager(
        profile=profile,
        account=account,
    )

    try:

        approved, message = manager.can_execute(
            signal
        )

    except Exception as exc:

        logger.exception(
            "Owner execution validation failed for %s: %s",
            getattr(signal, "pair", "?"),
            exc,
        )

        return (
            False,
            f"Owner execution validation failed: {exc}",
            None,
            owner_balance,
        )

    return approved, message, manager, owner_balance


# ============================================================
# OWNER EXECUTION DECISION
# ============================================================

async def run_owner_execution_decision(
    app: Application,
    signal: Any,
) -> None:
    """
    After a QUALIFIED signal has been validated and delivered, decide
    whether the account owner's own trade should go live -- either
    automatically (if their automation is ON and every gate passes)
    or via a manual Telegram approval prompt (if automation is OFF).

    This function never raises -- a failure here must not break
    signal delivery, which has already completed by the time this
    runs. All failures are logged and, where useful, reported to the
    owner via Telegram.
    """

    pair = getattr(signal, "pair", getattr(signal, "symbol", "?"))

    try:

        owner_approved, owner_message, owner_manager, owner_balance = (
            await prepare_owner_execution(signal)
        )

        if not owner_approved or owner_manager is None:

            logger.info(
                "Owner execution not prepared for %s: %s",
                pair,
                owner_message,
            )

            return

        decision = await decide_and_execute(
            signal,
            int(OWNER_CHAT_ID),
            owner_balance,
            owner_manager,
        )

        logger.info(
            "Owner execution decision for %s: %s | %s",
            pair,
            decision.outcome,
            decision.reason,
        )

        if decision.outcome == "AUTOMATION_DISABLED":

            # Deferred import: handlers.py imports _build_execution_context
            # from this module inside its own callback function (not at
            # module load time), so importing handlers here at call time
            # is safe and avoids a circular import at startup.
            from handlers import build_approval_keyboard

            token = add_pending_approval(
                signal,
                int(OWNER_CHAT_ID),
                owner_balance,
            )

            confidence = float(getattr(signal, "confidence", 0.0) or 0.0)
            direction = getattr(signal, "direction", "?")
            lot_size = getattr(signal, "safe_lot_size", "?")

            await app.bot.send_message(
                chat_id=OWNER_CHAT_ID,
                text=(
                    f"🟡 *Manual Approval Needed*\n\n"
                    f"Pair: `{pair}`\n"
                    f"Direction: `{direction}`\n"
                    f"Confidence: `{confidence:.1f}%`\n"
                    f"Lot size: `{lot_size}`\n"
                    f"Balance: `${owner_balance:,.2f}`\n\n"
                    f"Automation is OFF. Approve to place this live, "
                    f"or Skip to pass on it."
                ),
                reply_markup=build_approval_keyboard(token),
                parse_mode=ParseMode.MARKDOWN,
            )

        elif decision.outcome == "EXECUTED":

            ticket = (
                getattr(decision.order_result, "ticket", None)
                if decision.order_result
                else None
            )

            await app.bot.send_message(
                chat_id=OWNER_CHAT_ID,
                text=(
                    f"✅ *Live order executed automatically*\n\n"
                    f"Pair: `{pair}`\n"
                    f"Ticket: `{ticket}`\n"
                    f"{decision.reason}"
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

        elif decision.outcome == "EXECUTION_FAILED":

            await app.bot.send_message(
                chat_id=OWNER_CHAT_ID,
                text=(
                    f"⚠️ *Live execution attempt failed*\n\n"
                    f"Pair: `{pair}`\n"
                    f"{decision.reason}"
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

        # NOT_OWNER should never occur here since we pass
        # OWNER_CHAT_ID explicitly, but is handled defensively.
        # BELOW_MIN_CONFIDENCE / NOT_ELIGIBLE / DAILY_LIMIT_REACHED
        # are expected, routine outcomes -- logged above, no need to
        # message the owner for each one individually.

    except Exception as exc:

        logger.exception(
            "run_owner_execution_decision failed for %s: %s",
            pair,
            exc,
        )

        try:

            await app.bot.send_message(
                chat_id=OWNER_CHAT_ID,
                text=(
                    f"⚠️ Execution decision step crashed for "
                    f"`{pair}`: `{exc}`"
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

        except Exception:

            logger.exception(
                "Could not notify owner of execution-decision crash."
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
    Validate, persist and deliver a newly QUALIFIED signal, then
    run the owner-specific execution decision.

    ORDER:

        1. ExecutionManager validation (group/display sizing)
        2. MT5 order_check()
        3. Save signal
        4. Create outcome tracking
        5. Telegram private
        6. Telegram group
        7. Caller marks notification sent
        8. Owner execution decision (automated or manual-approval)

    Only step 8 can ever result in mt5.order_send() being called,
    and only for config.OWNER_CHAT_ID.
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
    # EXECUTION MANAGER (GROUP / DISPLAY SIZING)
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

    # --------------------------------------------------------
    # OWNER EXECUTION DECISION
    #
    # Runs after delivery so a problem here never blocks the
    # informational broadcast that just succeeded above.
    # --------------------------------------------------------

    await run_owner_execution_decision(
        app,
        signal,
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
        "Owner execution decision: enabled "
        "(automated if owner automation ON, "
        "manual-approval prompt if OFF)."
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