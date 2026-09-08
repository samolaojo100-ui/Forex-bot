"""
TrendGuard AI — Pending Manual Approvals

When automation is OFF for the account owner, a dry-run-approved
trade needs a manual "yes, place it live" confirmation -- either via
a Telegram inline button or the web dashboard -- before
execute_trade() is called.

Telegram's inline-button callback_data is limited to 64 bytes, and
the dashboard shouldn't need to round-trip a full trade object
either, so we keep the trade in memory here, keyed by a short token.

IMPORTANT LIMITATION:
    This store is in-memory. If the bot process restarts (e.g. a
    Railway redeploy) between a signal being sent for approval and
    the owner approving it (via Telegram or the dashboard), that
    pending approval is lost and will report "not found / expired".
    Given approvals are expected to happen within minutes of the
    signal being sent, this is an acceptable trade-off versus the
    complexity of persisting live Python objects to Postgres. If
    that becomes a real problem in practice, the fix is to persist
    only what's needed to rebuild the trade (pair, direction,
    entry/sl/tp, confidence) and re-run can_execute() at approval
    time instead of reusing the original object.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Optional


logger = logging.getLogger(__name__)


# ============================================================
# STORE
# ============================================================

_PENDING: dict[str, dict[str, Any]] = {}

_MAX_AGE_SECONDS = 15 * 60  # 15 minutes


def _cleanup_expired() -> None:
    """
    Drop any pending approvals older than _MAX_AGE_SECONDS.
    """

    now = time.time()

    expired = [
        token
        for token, entry in _PENDING.items()
        if now - entry["created_at"] > _MAX_AGE_SECONDS
    ]

    for token in expired:
        _PENDING.pop(token, None)

    if expired:
        logger.info(
            "Cleaned up %s expired pending approval(s).",
            len(expired),
        )


# ============================================================
# ADD
# ============================================================

def add_pending_approval(
    trade: Any,
    chat_id: int,
    balance: float,
) -> str:
    """
    Store a trade awaiting manual approval and return a short token
    to embed in a Telegram inline button's callback_data or a
    dashboard API call.
    """

    _cleanup_expired()

    token = uuid.uuid4().hex[:12]

    _PENDING[token] = {
        "trade": trade,
        "chat_id": int(chat_id),
        "balance": float(balance),
        "created_at": time.time(),
    }

    return token


# ============================================================
# GET
# ============================================================

def get_pending_approval(
    token: str,
) -> Optional[dict[str, Any]]:
    """
    Look up a pending approval by token. Returns None if it does not
    exist or has expired.
    """

    _cleanup_expired()

    return _PENDING.get(token)


# ============================================================
# LIST
# ============================================================

def list_pending_approvals() -> dict[str, dict[str, Any]]:
    """
    Return all currently pending approvals, keyed by token. Used by
    the web dashboard to render the approval queue.
    """

    _cleanup_expired()

    return dict(_PENDING)


# ============================================================
# REMOVE
# ============================================================

def remove_pending_approval(
    token: str,
) -> None:
    """
    Remove a pending approval once it has been acted on (approved,
    rejected, or otherwise resolved).
    """

    _PENDING.pop(token, None)