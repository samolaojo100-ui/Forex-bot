"""
TrendGuard AI — Setup Watcher

Signal lifecycle:

    IGNORE
      ↓
    WATCH
      ↓
    QUALIFIED
      ↓
    delivery / safety validation

Hard invalidation can occur from explicit blockers such as:
    - news_blocked
    - invalidated flag
    - hard_invalidated
    - is_invalidated

IMPORTANT:
    This module DOES NOT execute trades.
    It only manages setup lifecycle and notification state.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional


logger = logging.getLogger(__name__)


# ============================================================
# CONFIGURATION
# ============================================================

WATCH_MIN_CONFIDENCE = 60.0
QUALIFIED_CONFIDENCE = 75.0

WATCH_MAX_AGE_HOURS = 12.0


# ============================================================
# STATUS
# ============================================================

STATUS_IGNORE = "IGNORE"
STATUS_WATCH = "WATCH"
STATUS_QUALIFIED = "QUALIFIED"
STATUS_INVALIDATED = "INVALIDATED"


# ============================================================
# WATCHED SETUP
# ============================================================

@dataclass
class WatchedSetup:
    pair: str

    status: str = STATUS_IGNORE

    confidence: float = 0.0
    direction: str = ""

    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    qualified_at: Optional[datetime] = None

    last_signal: object = None

    notification_sent: bool = False


# ============================================================
# IN-MEMORY STORE
# ============================================================

_setups: dict[str, WatchedSetup] = {}


# ============================================================
# HELPERS
# ============================================================

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _get_key(pair: str) -> str:
    return str(pair).upper().strip()


# ============================================================
# GETTERS
# ============================================================

def get_setup(pair: str) -> Optional[WatchedSetup]:
    return _setups.get(_get_key(pair))


def get_all_setups() -> dict[str, WatchedSetup]:
    return _setups.copy()


def get_watched_setups() -> list[WatchedSetup]:
    return [
        setup
        for setup in _setups.values()
        if setup.status == STATUS_WATCH
    ]


def get_qualified_setups() -> list[WatchedSetup]:
    return [
        setup
        for setup in _setups.values()
        if setup.status == STATUS_QUALIFIED
    ]


# ============================================================
# REMOVE
# ============================================================

def remove_setup(pair: str) -> None:

    key = _get_key(pair)

    if key in _setups:

        del _setups[key]

        logger.info(
            "Removed setup for %s",
            pair,
        )


# ============================================================
# EXPIRATION
# ============================================================

def is_expired(setup: WatchedSetup) -> bool:

    age = _now() - setup.created_at

    return age > timedelta(
        hours=WATCH_MAX_AGE_HOURS
    )


def cleanup_expired_setups() -> None:

    expired_pairs = []

    for pair, setup in list(_setups.items()):

        if is_expired(setup):

            expired_pairs.append(pair)

    for pair in expired_pairs:

        logger.info(
            "Setup expired: %s",
            pair,
        )

        del _setups[pair]


# ============================================================
# HARD INVALIDATION
# ============================================================

def is_hard_invalidated(signal) -> bool:

    if signal is None:
        return True

    if bool(
        getattr(
            signal,
            "invalidated",
            False,
        )
    ):
        return True

    if bool(
        getattr(
            signal,
            "news_blocked",
            False,
        )
    ):
        return True

    if bool(
        getattr(
            signal,
            "hard_invalidated",
            False,
        )
    ):
        return True

    if bool(
        getattr(
            signal,
            "is_invalidated",
            False,
        )
    ):
        return True

    return False


# ============================================================
# STATUS CLASSIFICATION
# ============================================================

def classify_signal(signal) -> str:

    if signal is None:

        return STATUS_INVALIDATED

    if is_hard_invalidated(signal):

        return STATUS_INVALIDATED

    try:

        confidence = float(
            getattr(
                signal,
                "confidence",
                0.0,
            )
        )

    except (
        TypeError,
        ValueError,
    ):

        confidence = 0.0

    if confidence >= QUALIFIED_CONFIDENCE:

        return STATUS_QUALIFIED

    if confidence >= WATCH_MIN_CONFIDENCE:

        return STATUS_WATCH

    return STATUS_IGNORE


# ============================================================
# UPDATE FROM SIGNAL
# ============================================================

def update_from_signal(
    signal,
) -> tuple[
    Optional[WatchedSetup],
    Optional[str],
]:

    cleanup_expired_setups()

    if signal is None:

        return None, None

    pair = getattr(
        signal,
        "pair",
        None,
    )

    if not pair:

        logger.warning(
            "Signal has no pair."
        )

        return None, None

    key = _get_key(pair)

    new_status = classify_signal(signal)

    existing = _setups.get(key)

    # ========================================================
    # NEW SETUP
    # ========================================================

    if existing is None:

        now = _now()

        try:

            confidence = float(
                getattr(
                    signal,
                    "confidence",
                    0.0,
                )
            )

        except (
            TypeError,
            ValueError,
        ):

            confidence = 0.0

        setup = WatchedSetup(
            pair=str(pair),
            status=new_status,
            confidence=confidence,
            direction=str(
                getattr(
                    signal,
                    "direction",
                    "",
                )
            ),
            created_at=now,
            updated_at=now,
            qualified_at=(
                now
                if new_status == STATUS_QUALIFIED
                else None
            ),
            last_signal=signal,
            notification_sent=False,
        )

        _setups[key] = setup

        logger.info(
            "%s created with status %s",
            pair,
            new_status,
        )

        return setup, None

    # ========================================================
    # EXISTING SETUP
    # ========================================================

    previous_status = existing.status

    existing.status = new_status

    try:

        existing.confidence = float(
            getattr(
                signal,
                "confidence",
                0.0,
            )
        )

    except (
        TypeError,
        ValueError,
    ):

        existing.confidence = 0.0

    existing.direction = str(
        getattr(
            signal,
            "direction",
            "",
        )
    )

    existing.updated_at = _now()

    existing.last_signal = signal

    # ========================================================
    # ENTER QUALIFIED
    # ========================================================

    if (
        new_status == STATUS_QUALIFIED
        and previous_status != STATUS_QUALIFIED
    ):

        existing.qualified_at = _now()

        existing.notification_sent = False

        logger.info(
            "%s transitioned %s -> QUALIFIED",
            pair,
            previous_status,
        )

    # ========================================================
    # LEAVE QUALIFIED
    # ========================================================

    elif (
        previous_status == STATUS_QUALIFIED
        and new_status != STATUS_QUALIFIED
    ):

        existing.notification_sent = False

        logger.info(
            "%s transitioned QUALIFIED -> %s",
            pair,
            new_status,
        )

    # ========================================================
    # HARD INVALIDATION
    # ========================================================

    if new_status == STATUS_INVALIDATED:

        existing.notification_sent = False

        logger.info(
            "%s is INVALIDATED",
            pair,
        )

    return existing, previous_status


# ============================================================
# NOTIFICATION TRACKING
# ============================================================

def mark_notification_sent(pair: str) -> None:

    setup = get_setup(pair)

    if setup is None:

        logger.warning(
            "Cannot mark notification sent. "
            "Setup does not exist: %s",
            pair,
        )

        return

    if setup.status != STATUS_QUALIFIED:

        logger.warning(
            "Cannot mark notification sent. "
            "%s is %s.",
            pair,
            setup.status,
        )

        return

    setup.notification_sent = True

    setup.updated_at = _now()

    logger.info(
        "Notification marked sent for %s",
        pair,
    )


def can_send_notification(pair: str) -> bool:

    setup = get_setup(pair)

    if setup is None:

        return False

    if setup.status != STATUS_QUALIFIED:

        return False

    return not setup.notification_sent


# ============================================================
# DIAGNOSTICS
# ============================================================

def get_setup_summary() -> dict:

    cleanup_expired_setups()

    total = len(_setups)

    watch = sum(
        1
        for setup in _setups.values()
        if setup.status == STATUS_WATCH
    )

    qualified = sum(
        1
        for setup in _setups.values()
        if setup.status == STATUS_QUALIFIED
    )

    invalidated = sum(
        1
        for setup in _setups.values()
        if setup.status == STATUS_INVALIDATED
    )

    ignored = sum(
        1
        for setup in _setups.values()
        if setup.status == STATUS_IGNORE
    )

    return {
        "total": total,
        "watch": watch,
        "qualified": qualified,
        "invalidated": invalidated,
        "ignored": ignored,
    }


# ============================================================
# RESET
# ============================================================

def reset_setups() -> None:

    _setups.clear()

    logger.info(
        "Setup watcher store reset."
    )