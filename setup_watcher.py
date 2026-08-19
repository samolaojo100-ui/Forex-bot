"""
TrendGuard AI — Setup Watcher

Persistent setup lifecycle:

    IGNORE
    WATCH
    QUALIFIED
    DELIVERED
    INVALIDATED

The watcher does not place trades.

Responsibilities:

    - Persist WATCH/QUALIFIED lifecycle
    - Detect qualification transitions
    - Generate deterministic signal fingerprints
    - Track manual Telegram delivery
    - Prevent duplicate signal delivery
    - Preserve qualified setups when broker/risk safety fails
    - Expire stale setups
"""

from __future__ import annotations

import hashlib
import json
import logging

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


logger = logging.getLogger(
    "setup_watcher"
)


# ============================================================
# CONFIGURATION
# ============================================================

WATCH_MIN_CONFIDENCE = 60.0

AUTO_SIGNAL_CONFIDENCE = 75.0

WATCH_MAX_AGE_HOURS = 12.0

WATCHLIST_FILE = Path(
    "setup_watchlist.json"
)


# ============================================================
# DATA MODEL
# ============================================================

@dataclass
class WatchEntry:

    key: str

    pair: str

    direction: str

    confidence: float

    confluence: int

    mtf_aligned: bool

    entry: float

    sl: float

    tp1: float

    status: str

    created_at: str

    updated_at: str

    last_reason: str = ""

    last_price: float = 0.0

    # --------------------------------------------------------
    # Qualification identity
    # --------------------------------------------------------

    qualified_fingerprint: str = ""

    # --------------------------------------------------------
    # Delivery state
    #
    # This is deliberately separate from status.
    #
    # A setup can be:
    #
    #     QUALIFIED + pending delivery
    #
    # or:
    #
    #     QUALIFIED + delivered
    #
    # We do not make DELIVERED the primary lifecycle state
    # because the market setup itself can still exist.
    # --------------------------------------------------------

    delivery_status: str = "PENDING"

    delivered_fingerprint: str = ""

    delivered_at: str = ""

    delivery_attempts: int = 0


# ============================================================
# TIME
# ============================================================

def _now() -> datetime:

    return datetime.now(
        timezone.utc
    )


def _iso_now() -> str:

    return _now().isoformat()


def _age_hours(
    timestamp: str,
) -> float:

    try:

        created = datetime.fromisoformat(
            timestamp
        )

        if created.tzinfo is None:

            created = created.replace(
                tzinfo=timezone.utc
            )

        return (
            _now() - created
        ).total_seconds() / 3600.0

    except Exception:

        return 999999.0


# ============================================================
# STORAGE
# ============================================================

def _load_watchlist() -> Dict[str, dict]:

    if not WATCHLIST_FILE.exists():

        return {}

    try:

        with WATCHLIST_FILE.open(
            "r",
            encoding="utf-8",
        ) as handle:

            data = json.load(
                handle
            )

        if isinstance(
            data,
            dict,
        ):

            return data

    except Exception as exc:

        logger.error(
            "Could not load watchlist: %s",
            exc,
        )

    return {}


def _save_watchlist(
    data: Dict[str, dict],
) -> None:

    temp_file = (
        WATCHLIST_FILE.with_suffix(
            ".tmp"
        )
    )

    with temp_file.open(
        "w",
        encoding="utf-8",
    ) as handle:

        json.dump(
            data,
            handle,
            indent=2,
        )

    temp_file.replace(
        WATCHLIST_FILE
    )


# ============================================================
# KEY
# ============================================================

def signal_key(
    pair: str,
    direction: str,
) -> str:

    return (
        f"{pair.strip().upper()}:"
        f"{direction.strip().upper()}"
    )


# ============================================================
# SAFE EXTRACTION
# ============================================================

def _signal_float(
    signal: Any,
    name: str,
) -> float:

    try:

        return float(
            getattr(
                signal,
                name,
                0.0,
            )
            or 0.0
        )

    except Exception:

        return 0.0


def _signal_int(
    signal: Any,
    name: str,
) -> int:

    try:

        return int(
            getattr(
                signal,
                name,
                0,
            )
            or 0
        )

    except Exception:

        return 0


def _signal_bool(
    signal: Any,
    name: str,
) -> bool:

    try:

        return bool(
            getattr(
                signal,
                name,
                False,
            )
        )

    except Exception:

        return False


def _signal_string(
    signal: Any,
    name: str,
) -> str:

    try:

        return str(
            getattr(
                signal,
                name,
                "",
            )
            or ""
        ).strip()

    except Exception:

        return ""


def _signal_reasons(
    signal: Any,
) -> list[str]:

    try:

        reasons = getattr(
            signal,
            "no_trade_reasons",
            [],
        )

        return [
            str(reason)
            for reason in (
                reasons or []
            )
        ]

    except Exception:

        return []


# ============================================================
# SIGNAL FINGERPRINT
# ============================================================

def signal_fingerprint(
    signal: Any,
) -> str:
    """
    Create a deterministic identity for the actual signal.

    Pair/direction alone are NOT sufficient because the same
    pair can legitimately generate a new signal later.

    The fingerprint therefore incorporates the executable
    signal characteristics that matter to manual delivery.

    Returns:
        64-character SHA-256 hexadecimal string.
    """

    payload = {
        "pair": _signal_string(
            signal,
            "pair",
        ).upper(),

        "direction": _signal_string(
            signal,
            "direction",
        ).upper(),

        "confidence": round(
            _signal_float(
                signal,
                "confidence",
            ),
            6,
        ),

        "confluence": _signal_int(
            signal,
            "confluence",
        ),

        "mtf_aligned": _signal_bool(
            signal,
            "mtf_aligned",
        ),

        "entry": round(
            _signal_float(
                signal,
                "entry",
            ),
            10,
        ),

        "sl": round(
            _signal_float(
                signal,
                "sl",
            ),
            10,
        ),

        "tp1": round(
            _signal_float(
                signal,
                "tp1",
            ),
            10,
        ),

        "no_trade": _signal_bool(
            signal,
            "no_trade",
        ),
    }

    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(
            ",",
            ":",
        ),
    )

    return hashlib.sha256(
        canonical.encode(
            "utf-8"
        )
    ).hexdigest()


# ============================================================
# STRUCTURAL BLOCK
# ============================================================

def _is_structurally_blocked(
    signal: Any,
) -> bool:

    for reason in _signal_reasons(
        signal
    ):

        text = reason.lower()

        if (
            "entry on support" in text
            or
            "entry on resistance" in text
            or
            "tp1 has nearby structural" in text
        ):

            return True

    return False


# ============================================================
# EVALUATE SIGNAL
# ============================================================

def evaluate_signal(
    signal: Any,
) -> tuple[str, str]:

    confidence = _signal_float(
        signal,
        "confidence",
    )

    no_trade = _signal_bool(
        signal,
        "no_trade",
    )

    structural_block = (
        _is_structurally_blocked(
            signal
        )
    )

    # --------------------------------------------------------
    # Too weak
    # --------------------------------------------------------

    if confidence < WATCH_MIN_CONFIDENCE:

        return (
            "IGNORE",
            (
                f"Confidence {confidence:.0f}% "
                f"< {WATCH_MIN_CONFIDENCE:.0f}%."
            ),
        )

    # --------------------------------------------------------
    # Fully strategy-qualified
    # --------------------------------------------------------

    if (
        confidence >= AUTO_SIGNAL_CONFIDENCE
        and not structural_block
        and not no_trade
    ):

        return (
            "QUALIFIED",
            (
                f"Confidence {confidence:.0f}% "
                f">= {AUTO_SIGNAL_CONFIDENCE:.0f}% "
                "and strategy gates passed."
            ),
        )

    # --------------------------------------------------------
    # Strong but structure blocked
    # --------------------------------------------------------

    if structural_block:

        return (
            "WATCH",
            (
                "Strong setup but "
                "entry/TP structure is not ready."
            ),
        )

    # --------------------------------------------------------
    # Another strategy gate
    # --------------------------------------------------------

    if no_trade:

        return (
            "WATCH",
            (
                "Confidence is strong but "
                "another strategy gate is active."
            ),
        )

    # --------------------------------------------------------
    # 60–74%
    # --------------------------------------------------------

    return (
        "WATCH",
        (
            f"Confidence {confidence:.0f}% "
            f"is below the "
            f"{AUTO_SIGNAL_CONFIDENCE:.0f}% "
            "qualification threshold."
        ),
    )


# ============================================================
# NORMALIZE OLD RECORDS
# ============================================================

def _normalize_record(
    record: dict,
) -> dict:
    """
    Upgrade older setup_watchlist.json records safely.

    Existing deployments may not have the newer delivery
    fields. This function adds them without destroying data.
    """

    record.setdefault(
        "qualified_fingerprint",
        "",
    )

    record.setdefault(
        "delivery_status",
        "PENDING",
    )

    record.setdefault(
        "delivered_fingerprint",
        "",
    )

    record.setdefault(
        "delivered_at",
        "",
    )

    record.setdefault(
        "delivery_attempts",
        0,
    )

    return record


# ============================================================
# UPDATE FROM LIVE SIGNAL
# ============================================================

def update_from_signal(
    signal: Any,
) -> Optional[WatchEntry]:
    """
    Update the persistent setup lifecycle from a fresh signal.

    Important behavior:

        WATCH -> QUALIFIED
            creates a new qualification fingerprint.

        QUALIFIED -> QUALIFIED
            preserves the existing fingerprint when the signal
            is materially unchanged.

        QUALIFIED -> WATCH
            clears pending qualification delivery state.

        INVALIDATED -> QUALIFIED
            starts a completely new lifecycle.

    Returns:
        WatchEntry for active WATCH/QUALIFIED states.
        None for IGNORE/invalid signals.
    """

    if signal is None:

        logger.warning(
            "Watcher received None signal."
        )

        return None

    pair = str(
        getattr(
            signal,
            "pair",
            "",
        )
        or ""
    ).strip().upper()

    direction = str(
        getattr(
            signal,
            "direction",
            "",
        )
        or ""
    ).strip().upper()

    if not pair or not direction:

        logger.warning(
            "Watcher rejected signal with "
            "missing pair/direction."
        )

        return None

    status, reason = evaluate_signal(
        signal
    )

    now = _iso_now()

    data = _load_watchlist()

    key = signal_key(
        pair,
        direction,
    )

    existing = data.get(
        key
    )

    if existing is not None:

        existing = _normalize_record(
            existing
        )

    # ========================================================
    # IGNORE
    # ========================================================

    if status == "IGNORE":

        if existing:

            existing["status"] = (
                "INVALIDATED"
            )

            existing["updated_at"] = now

            existing["last_reason"] = reason

            existing[
                "qualified_fingerprint"
            ] = ""

            existing[
                "delivery_status"
            ] = "PENDING"

            existing[
                "delivered_fingerprint"
            ] = ""

            existing[
                "delivered_at"
            ] = ""

            data[key] = existing

            _save_watchlist(
                data
            )

        return None

    # ========================================================
    # EXISTING LIFECYCLE
    # ========================================================

    if existing:

        previous_status = existing.get(
            "status",
            "INVALIDATED",
        )

        previous_fingerprint = (
            existing.get(
                "qualified_fingerprint",
                "",
            )
            or ""
        )

        previous_delivered = (
            existing.get(
                "delivered_fingerprint",
                "",
            )
            or ""
        )

        # ----------------------------------------------------
        # Re-entering after invalidation.
        # ----------------------------------------------------

        if previous_status in (
            "INVALIDATED",
            "IGNORE",
        ):

            created_at = now

            qualified_fingerprint = ""

            delivery_status = "PENDING"

            delivered_fingerprint = ""

            delivered_at = ""

            delivery_attempts = 0

        else:

            created_at = existing.get(
                "created_at",
                now,
            )

            qualified_fingerprint = (
                previous_fingerprint
            )

            delivery_status = (
                existing.get(
                    "delivery_status",
                    "PENDING",
                )
            )

            delivered_fingerprint = (
                previous_delivered
            )

            delivered_at = (
                existing.get(
                    "delivered_at",
                    "",
                )
                or ""
            )

            delivery_attempts = int(
                existing.get(
                    "delivery_attempts",
                    0,
                )
                or 0
            )

    else:

        created_at = now

        qualified_fingerprint = ""

        delivery_status = "PENDING"

        delivered_fingerprint = ""

        delivered_at = ""

        delivery_attempts = 0

        previous_status = (
            "INVALIDATED"
        )

        previous_fingerprint = ""

    # ========================================================
    # QUALIFICATION TRANSITION
    # ========================================================

    if status == "QUALIFIED":

        current_fingerprint = (
            signal_fingerprint(
                signal
            )
        )

        # ----------------------------------------------------
        # New/different qualified signal.
        # ----------------------------------------------------

        if (
            current_fingerprint
            != qualified_fingerprint
        ):

            qualified_fingerprint = (
                current_fingerprint
            )

            delivery_status = "PENDING"

            # Do NOT delete the historical delivered
            # fingerprint. It is useful for diagnostics.
            #
            # However, it must not prevent this new signal
            # from being delivered.

            delivered_fingerprint = (
                delivered_fingerprint
                if delivered_fingerprint
                else ""
            )

            delivered_at = ""

            delivery_attempts = 0

            logger.info(
                "Watcher: new qualified "
                "fingerprint for %s %s — %s",
                pair,
                direction,
                current_fingerprint[:12],
            )

        # ----------------------------------------------------
        # Same qualified signal.
        # ----------------------------------------------------

        else:

            logger.debug(
                "Watcher: existing qualified "
                "fingerprint retained for %s %s — %s",
                pair,
                direction,
                current_fingerprint[:12],
            )

    # ========================================================
    # DEMOTION TO WATCH
    # ========================================================

    elif status == "WATCH":

        # ----------------------------------------------------
        # The strategy is no longer qualified.
        #
        # Do not consider the previous qualification delivered
        # for a future re-qualification.
        # ----------------------------------------------------

        qualified_fingerprint = ""

        delivery_status = "PENDING"

        delivered_at = ""

        delivery_attempts = 0

        logger.debug(
            "Watcher: %s %s remains WATCH.",
            pair,
            direction,
        )

    # ========================================================
    # CREATE RECORD
    # ========================================================

    entry = WatchEntry(

        key=key,

        pair=pair,

        direction=direction,

        confidence=_signal_float(
            signal,
            "confidence",
        ),

        confluence=_signal_int(
            signal,
            "confluence",
        ),

        mtf_aligned=_signal_bool(
            signal,
            "mtf_aligned",
        ),

        entry=_signal_float(
            signal,
            "entry",
        ),

        sl=_signal_float(
            signal,
            "sl",
        ),

        tp1=_signal_float(
            signal,
            "tp1",
        ),

        status=status,

        created_at=created_at,

        updated_at=now,

        last_reason=reason,

        last_price=_signal_float(
            signal,
            "entry",
        ),

        qualified_fingerprint=(
            qualified_fingerprint
        ),

        delivery_status=(
            delivery_status
        ),

        delivered_fingerprint=(
            delivered_fingerprint
        ),

        delivered_at=(
            delivered_at
        ),

        delivery_attempts=(
            delivery_attempts
        ),
    )

    data[key] = asdict(
        entry
    )

    _save_watchlist(
        data
    )

    logger.info(
        "Watcher: %s %s %s — %.0f%%",
        pair,
        direction,
        status,
        entry.confidence,
    )

    return entry


# ============================================================
# DELIVERY STATE
# ============================================================

def is_signal_delivered(
    pair: str,
    direction: str,
    fingerprint: str,
) -> bool:
    """
    Determine whether this exact signal fingerprint has already
    been successfully delivered.

    Pair/direction alone is deliberately insufficient.
    """

    if not fingerprint:

        return False

    data = _load_watchlist()

    key = signal_key(
        pair,
        direction,
    )

    record = data.get(
        key
    )

    if not record:

        return False

    record = _normalize_record(
        record
    )

    delivered_fingerprint = (
        record.get(
            "delivered_fingerprint",
            "",
        )
        or ""
    )

    delivery_status = (
        record.get(
            "delivery_status",
            "PENDING",
        )
        or "PENDING"
    )

    return (
        delivery_status == "DELIVERED"
        and
        delivered_fingerprint
        == fingerprint
    )


def mark_signal_delivered(
    pair: str,
    direction: str,
    fingerprint: str,
) -> bool:
    """
    Persist successful manual delivery.

    Returns:
        True if state was persisted.
        False if the setup/fingerprint was invalid.
    """

    if not fingerprint:

        logger.error(
            "Cannot mark delivery without "
            "a signal fingerprint."
        )

        return False

    data = _load_watchlist()

    key = signal_key(
        pair,
        direction,
    )

    record = data.get(
        key
    )

    if record is None:

        logger.error(
            "Cannot mark signal delivered — "
            "setup does not exist: %s",
            key,
        )

        return False

    record = _normalize_record(
        record
    )

    record[
        "delivery_status"
    ] = "DELIVERED"

    record[
        "delivered_fingerprint"
    ] = fingerprint

    record[
        "delivered_at"
    ] = _iso_now()

    record[
        "delivery_attempts"
    ] = int(
        record.get(
            "delivery_attempts",
            0,
        )
        or 0
    ) + 1

    record[
        "updated_at"
    ] = _iso_now()

    data[key] = record

    try:

        _save_watchlist(
            data
        )

    except Exception as exc:

        logger.error(
            "Could not persist delivery state "
            "for %s: %s",
            key,
            exc,
            exc_info=True,
        )

        return False

    logger.info(
        "Watcher delivery marked DELIVERED — "
        "%s fingerprint=%s",
        key,
        fingerprint[:12],
    )

    return True


def mark_delivery_attempt(
    pair: str,
    direction: str,
) -> bool:
    """
    Increment delivery attempts without marking the signal
    as successfully delivered.

    Useful for diagnostics and retry monitoring.
    """

    data = _load_watchlist()

    key = signal_key(
        pair,
        direction,
    )

    record = data.get(
        key
    )

    if record is None:

        return False

    record = _normalize_record(
        record
    )

    record[
        "delivery_attempts"
    ] = int(
        record.get(
            "delivery_attempts",
            0,
        )
        or 0
    ) + 1

    record[
        "delivery_status"
    ] = "PENDING"

    record[
        "updated_at"
    ] = _iso_now()

    data[key] = record

    try:

        _save_watchlist(
            data
        )

    except Exception as exc:

        logger.error(
            "Could not persist delivery attempt "
            "for %s: %s",
            key,
            exc,
        )

        return False

    return True


# ============================================================
# DEMOTE QUALIFIED → WATCH
# ============================================================

def demote_qualified_to_watch(
    pair: str,
    direction: str,
    reason: str,
) -> Optional[WatchEntry]:
    """
    Keep the setup alive as WATCH when it reached 75%
    but failed the broker/risk safety gate.

    We do NOT invalidate the market setup merely because
    the account/broker could not execute it.
    """

    data = _load_watchlist()

    key = signal_key(
        pair,
        direction,
    )

    existing = data.get(
        key
    )

    if existing is None:

        return None

    existing = _normalize_record(
        existing
    )

    existing[
        "status"
    ] = "WATCH"

    existing[
        "updated_at"
    ] = _iso_now()

    existing[
        "last_reason"
    ] = reason

    # --------------------------------------------------------
    # Safety failure is not a successful delivery.
    # --------------------------------------------------------

    existing[
        "qualified_fingerprint"
    ] = ""

    existing[
        "delivery_status"
    ] = "PENDING"

    existing[
        "delivered_at"
    ] = ""

    existing[
        "delivery_attempts"
    ] = 0

    data[key] = existing

    _save_watchlist(
        data
    )

    try:

        return WatchEntry(
            **existing
        )

    except TypeError as exc:

        logger.error(
            "Could not rebuild WatchEntry after "
            "demotion of %s: %s",
            key,
            exc,
        )

        return None


# ============================================================
# EXPIRE
# ============================================================

def expire_old_setups() -> int:

    data = _load_watchlist()

    changed = 0

    for key, record in list(
        data.items()
    ):

        record = _normalize_record(
            record
        )

        status = record.get(
            "status"
        )

        if status not in (
            "WATCH",
            "QUALIFIED",
        ):

            continue

        age = _age_hours(
            record.get(
                "created_at",
                "",
            )
        )

        if age > WATCH_MAX_AGE_HOURS:

            record[
                "status"
            ] = "INVALIDATED"

            record[
                "updated_at"
            ] = _iso_now()

            record[
                "last_reason"
            ] = (
                "Watch setup expired."
            )

            record[
                "qualified_fingerprint"
            ] = ""

            record[
                "delivery_status"
            ] = "PENDING"

            data[key] = record

            changed += 1

    if changed:

        _save_watchlist(
            data
        )

    return changed


# ============================================================
# ACTIVE WATCH
# ============================================================

def get_watched_setups() -> list[WatchEntry]:

    expire_old_setups()

    data = _load_watchlist()

    result = []

    for record in data.values():

        record = _normalize_record(
            record
        )

        if record.get(
            "status"
        ) != "WATCH":

            continue

        try:

            result.append(
                WatchEntry(
                    **record
                )
            )

        except TypeError as exc:

            logger.warning(
                "Skipping malformed WATCH "
                "record: %s",
                exc,
            )

    return sorted(
        result,
        key=lambda item: item.confidence,
        reverse=True,
    )


# ============================================================
# QUALIFIED
# ============================================================

def get_qualified_setups() -> list[WatchEntry]:

    expire_old_setups()

    data = _load_watchlist()

    result = []

    for record in data.values():

        record = _normalize_record(
            record
        )

        if record.get(
            "status"
        ) != "QUALIFIED":

            continue

        try:

            result.append(
                WatchEntry(
                    **record
                )
            )

        except TypeError as exc:

            logger.warning(
                "Skipping malformed QUALIFIED "
                "record: %s",
                exc,
            )

    return sorted(
        result,
        key=lambda item: item.confidence,
        reverse=True,
    )


# ============================================================
# PENDING DELIVERY
# ============================================================

def get_pending_delivery_setups() -> list[WatchEntry]:
    """
    Return QUALIFIED setups whose current fingerprint has not
    been successfully delivered.
    """

    expire_old_setups()

    data = _load_watchlist()

    result = []

    for record in data.values():

        record = _normalize_record(
            record
        )

        if record.get(
            "status"
        ) != "QUALIFIED":

            continue

        if record.get(
            "delivery_status"
        ) == "DELIVERED":

            continue

        try:

            result.append(
                WatchEntry(
                    **record
                )
            )

        except TypeError:

            continue

    return sorted(
        result,
        key=lambda item: item.confidence,
        reverse=True,
    )


# ============================================================
# REMOVE / INVALIDATE
# ============================================================

def remove_setup(
    pair: str,
    direction: str,
    reason: str = "",
) -> None:

    data = _load_watchlist()

    key = signal_key(
        pair,
        direction,
    )

    if key not in data:

        return

    record = _normalize_record(
        data[key]
    )

    record[
        "status"
    ] = "INVALIDATED"

    record[
        "updated_at"
    ] = _iso_now()

    record[
        "last_reason"
    ] = reason

    record[
        "qualified_fingerprint"
    ] = ""

    record[
        "delivery_status"
    ] = "PENDING"

    data[key] = record

    _save_watchlist(
        data
    )


# ============================================================
# SUMMARY
# ============================================================

def watcher_summary() -> dict:

    expire_old_setups()

    data = _load_watchlist()

    summary = {
        "WATCH": 0,
        "QUALIFIED": 0,
        "INVALIDATED": 0,
        "PENDING_DELIVERY": 0,
        "DELIVERED": 0,
        "total": len(data),
    }

    for raw_record in data.values():

        record = _normalize_record(
            raw_record
        )

        status = record.get(
            "status",
            "INVALIDATED",
        )

        if status in (
            "WATCH",
            "QUALIFIED",
            "INVALIDATED",
        ):

            summary[status] += 1

        if (
            status == "QUALIFIED"
            and
            record.get(
                "delivery_status"
            ) != "DELIVERED"
        ):

            summary[
                "PENDING_DELIVERY"
            ] += 1

        if (
            record.get(
                "delivery_status"
            )
            == "DELIVERED"
        ):

            summary[
                "DELIVERED"
            ] += 1

    return summary