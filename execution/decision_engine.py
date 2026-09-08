"""
TrendGuard AI — Execution Decision Engine

Decides, for a QUALIFIED signal that has already passed
ExecutionManager.can_execute() (dry-run / MT5 order_check approved),
whether a LIVE order should actually be submitted.

============================================================
IMPORTANT — SINGLE-ACCOUNT ARCHITECTURE
============================================================

This bot connects to exactly ONE MetaTrader 5 terminal/account —
whichever broker account is logged in on the machine running the
scheduler.

Only ONE Telegram user's settings can ever gate a real
mt5.order_send() call: the account owner, identified by
config.OWNER_CHAT_ID.

Every other Telegram user's balance / automation_enabled /
daily-limit settings (stored the same way, via db.py) are
INFORMATIONAL ONLY. They can be used to size and label the signal
message shown to that user, but they never cause a live order to be
placed, because there is no mechanism in this codebase to route an
order to any broker account other than the one MT5 is connected to.

Supporting real multi-user live execution (each user trading their
own separate broker account) would require a different execution
backend entirely — e.g. one MT5 terminal process per user, or
switching to a broker with a genuine multi-account REST API — not a
change to this file.
============================================================

TWO ENTRY POINTS:

    decide_and_execute()
        The AUTOMATED path. Checks confidence, automation_enabled,
        balance tier, and the daily limit before ever calling
        execute_trade(). Used by scheduler.py right after a signal
        passes can_execute().

    execute_manual_approval()
        The MANUAL path. Used when the owner taps "Approve" on a
        Telegram inline button for a trade that was held back
        because automation was OFF. Skips the automation_enabled
        and daily-limit gates (a human already made the call) but
        still requires an approved dry-run validation, still logs
        to the audit table, and still only ever executes for the
        account owner.
============================================================
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from config import OWNER_CHAT_ID

from db import (
    get_automation_enabled,
    get_automated_decision_count_today,
    increment_automated_decision_count,
    save_automated_execution,
)

from execution.execution_manager import ExecutionManager
from execution.mt5_validator import MT5OrderResult


logger = logging.getLogger(__name__)


# ============================================================
# GLOBAL CONFIG
#
# Settings here apply to every user / every signal, as opposed to
# per-user settings (balance, automation_enabled) which live in the
# database.
# ============================================================

GLOBAL_MIN_CONFIDENCE = 68.0


# ============================================================
# DAILY LIMIT TIERS
# ============================================================

def get_daily_limit(balance: float) -> int:
    """
    Return the maximum number of automated live-execution decisions
    allowed per day for a given account balance.

    Tiers:
        below $10   -> 0  (not eligible for automation)
        $10 - $50   -> 5
        above $50   -> 10
    """

    try:
        balance = float(balance)
    except (TypeError, ValueError):
        return 0

    if balance < 10:
        return 0

    if balance <= 50:
        return 5

    return 10


# ============================================================
# DECISION RESULT
# ============================================================

@dataclass
class ExecutionDecision:
    """
    Outcome of an execution-decision step for one trade.

    outcome is one of:

        "NOT_OWNER"
            This chat_id is not the account owner. No live
            execution is possible for it under this architecture;
            informational only.

        "BELOW_MIN_CONFIDENCE"
            Signal confidence is below the global automation
            threshold (GLOBAL_MIN_CONFIDENCE). Only checked by
            decide_and_execute(), not execute_manual_approval().

        "AUTOMATION_DISABLED"
            The owner has automation_enabled=False. A manual
            approval step is required before any live order.
            Returned by decide_and_execute() only.

        "NOT_ELIGIBLE"
            The owner's balance is below the $10 minimum for
            automation. Returned by decide_and_execute() only.

        "DAILY_LIMIT_REACHED"
            The owner has automation enabled but has already used
            up today's tier limit. Returned by decide_and_execute()
            only -- manual approvals are not subject to this limit.

        "EXECUTED"
            A live order was submitted and MT5 reported success.

        "EXECUTION_FAILED"
            A live order was attempted but MT5 rejected it, or the
            attempt errored, or the trade was missing a prior
            approved dry-run validation.
    """

    outcome: str
    reason: str
    order_result: Optional[MT5OrderResult] = None


# ============================================================
# SHARED VALIDATION
# ============================================================

def _validation_ok(trade: Any) -> tuple[bool, str]:
    """
    Confirm the trade carries an approved dry-run validation.
    Shared by both entry points below.
    """

    validation = getattr(trade, "mt5_validation", None)

    if validation is None or not getattr(validation, "approved", False):
        return (
            False,
            (
                "No approved dry-run validation is attached to this "
                "trade. Run execution_manager.can_execute(trade) "
                "first and confirm it returned True."
            ),
        )

    return True, ""


async def _run_execution_and_log(
    trade: Any,
    chat_id: int,
    execution_manager: ExecutionManager,
    count_against_automation_limit: bool,
) -> tuple[bool, str, Optional[MT5OrderResult]]:
    """
    Shared final step: flip the process-level kill switch, call
    execute_trade(), then log the attempt to the audit table and
    (optionally) the automated-decision daily counter.
    """

    execution_manager.order_send_enabled = True

    try:
        success, message, order_result = execution_manager.execute_trade(
            trade
        )
    except Exception as exc:
        logger.exception(
            "execute_trade() raised an exception for chat_id=%s: %s",
            chat_id,
            exc,
        )
        success = False
        message = f"execute_trade() raised an exception: {exc}"
        order_result = None

    if count_against_automation_limit:
        try:
            await increment_automated_decision_count(chat_id)
        except Exception:
            logger.exception(
                "Failed to increment automated decision count for %s",
                chat_id,
            )

    try:
        await save_automated_execution(
            chat_id=chat_id,
            pair=str(
                getattr(trade, "pair", getattr(trade, "symbol", ""))
            ),
            direction=str(getattr(trade, "direction", "")),
            success=success,
            reason=message,
            ticket=(
                getattr(order_result, "ticket", None)
                if order_result is not None
                else None
            ),
            retcode=(
                getattr(order_result, "retcode", None)
                if order_result is not None
                else None
            ),
        )
    except Exception:
        logger.exception(
            "Failed to write automated execution audit log for %s",
            chat_id,
        )

    return success, message, order_result


# ============================================================
# AUTOMATED PATH
# ============================================================

async def decide_and_execute(
    trade: Any,
    chat_id: int,
    balance: float,
    execution_manager: ExecutionManager,
) -> ExecutionDecision:
    """
    Decide whether to place a live order for `trade` on behalf of
    `chat_id`, and do so if every automation gate passes.

    Safe to call for every Telegram user a signal is delivered to.
    For anyone other than OWNER_CHAT_ID it returns NOT_OWNER
    immediately without touching MT5, the daily counter, or the
    audit log.
    """

    ok, reason = _validation_ok(trade)

    if not ok:
        return ExecutionDecision(outcome="EXECUTION_FAILED", reason=reason)

    if int(chat_id) != int(OWNER_CHAT_ID):

        return ExecutionDecision(
            outcome="NOT_OWNER",
            reason=(
                "This chat_id is not the account owner. Their "
                "balance/automation settings are informational only "
                "under the current single-MT5-account architecture."
            ),
        )

    try:
        confidence = float(getattr(trade, "confidence", 0.0) or 0.0)
    except (TypeError, ValueError):
        confidence = 0.0

    if confidence < GLOBAL_MIN_CONFIDENCE:

        return ExecutionDecision(
            outcome="BELOW_MIN_CONFIDENCE",
            reason=(
                f"Confidence {confidence:.1f}% is below the global "
                f"automation threshold {GLOBAL_MIN_CONFIDENCE:.1f}%."
            ),
        )

    try:
        automation_enabled = await get_automation_enabled(chat_id)
    except Exception as exc:
        logger.exception(
            "Failed to read automation_enabled for %s: %s",
            chat_id,
            exc,
        )
        return ExecutionDecision(
            outcome="EXECUTION_FAILED",
            reason=f"Could not read automation setting: {exc}",
        )

    if not automation_enabled:

        return ExecutionDecision(
            outcome="AUTOMATION_DISABLED",
            reason=(
                "Automation is OFF for the account owner. A manual "
                "approval step is required before this trade can be "
                "executed live."
            ),
        )

    daily_limit = get_daily_limit(balance)

    if daily_limit <= 0:

        return ExecutionDecision(
            outcome="NOT_ELIGIBLE",
            reason=(
                f"Account balance ${float(balance):,.2f} does not "
                "qualify for automated execution (minimum $10 "
                "required)."
            ),
        )

    try:
        count_today = await get_automated_decision_count_today(chat_id)
    except Exception as exc:
        logger.exception(
            "Failed to read today's automated decision count for %s: %s",
            chat_id,
            exc,
        )
        return ExecutionDecision(
            outcome="EXECUTION_FAILED",
            reason=f"Could not read daily decision count: {exc}",
        )

    if count_today >= daily_limit:

        return ExecutionDecision(
            outcome="DAILY_LIMIT_REACHED",
            reason=(
                f"Daily automated-execution limit reached: "
                f"{count_today}/{daily_limit} for balance tier "
                f"${float(balance):,.2f}."
            ),
        )

    success, message, order_result = await _run_execution_and_log(
        trade,
        chat_id,
        execution_manager,
        count_against_automation_limit=True,
    )

    if success:
        return ExecutionDecision(
            outcome="EXECUTED",
            reason=message,
            order_result=order_result,
        )

    return ExecutionDecision(
        outcome="EXECUTION_FAILED",
        reason=message,
        order_result=order_result,
    )


# ============================================================
# MANUAL PATH  (Telegram "Approve" button)
# ============================================================

async def execute_manual_approval(
    trade: Any,
    chat_id: int,
    execution_manager: ExecutionManager,
) -> ExecutionDecision:
    """
    Execute a trade that the owner manually approved via the
    Telegram inline button, after automation held it back.

    Skips the automation_enabled and daily-limit checks (a human
    already made this specific call) but still requires:

        - an approved dry-run validation on the trade, and
        - chat_id to be the account owner.

    Still writes to the audit log, but does NOT count against the
    automated-decision daily counter, since that counter tracks the
    bot's own automated calls, not human-approved ones.
    """

    ok, reason = _validation_ok(trade)

    if not ok:
        return ExecutionDecision(outcome="EXECUTION_FAILED", reason=reason)

    if int(chat_id) != int(OWNER_CHAT_ID):

        return ExecutionDecision(
            outcome="NOT_OWNER",
            reason=(
                "Manual approval was requested for a chat_id that is "
                "not the account owner. Refusing -- only the owner's "
                "account can receive a live order."
            ),
        )

    success, message, order_result = await _run_execution_and_log(
        trade,
        chat_id,
        execution_manager,
        count_against_automation_limit=False,
    )

    if success:
        return ExecutionDecision(
            outcome="EXECUTED",
            reason=message,
            order_result=order_result,
        )

    return ExecutionDecision(
        outcome="EXECUTION_FAILED",
        reason=message,
        order_result=order_result,
    )