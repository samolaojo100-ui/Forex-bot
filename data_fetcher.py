"""
TrendGuard AI — Market Data Fetcher

Provider:
    Twelve Data

Purpose:
    Fetch and cache OHLCV market data while respecting Twelve Data
    per-minute and daily credit limits.

Returns:

    {
        "EUR/USD": {
            "15min": DataFrame,
            "1h": DataFrame,
            "4h": DataFrame,
            "1day": DataFrame,
        }
    }

IMPORTANT:
    This module only retrieves market data.
    It does NOT place trades.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import aiohttp
import pandas as pd

from config import (
    TWELVEDATA_API_KEY,
    TIMEFRAMES,
)


logger = logging.getLogger(__name__)


# ============================================================
# CONFIGURATION
# ============================================================

BASE_URL = "https://api.twelvedata.com"

# Twelve Data Basic plan limits.
MAX_PER_MINUTE = 8
DAILY_CREDIT_LIMIT = 800

# Leave a safety margin rather than consuming the entire quota.
DAILY_SAFE_BUDGET = 650

# Number of candles requested from Twelve Data.
OUTPUT_SIZE = 100

# Persisted locally so restarting the bot does not immediately
# forget how many requests it has made today.
QUOTA_STATE_FILE = Path(".twelvedata_quota.json")


# ============================================================
# CACHE
# ============================================================

# Cache TTL by timeframe.
#
# 15m data  -> refresh roughly every 30 minutes
# 1h data   -> refresh roughly every 2 hours
# 4h data   -> refresh roughly every 6 hours
# 1day data -> refresh roughly every 12 hours
#
# This dramatically reduces unnecessary Twelve Data credits.

CACHE_TTL = {
    "1min": 60,
    "5min": 180,
    "15min": 30 * 60,
    "30min": 60 * 60,
    "1h": 2 * 60 * 60,
    "2h": 3 * 60 * 60,
    "4h": 6 * 60 * 60,
    "8h": 8 * 60 * 60,
    "1day": 12 * 60 * 60,
    "1week": 24 * 60 * 60,
    "1month": 24 * 60 * 60,
}


@dataclass
class CacheEntry:
    dataframe: pd.DataFrame
    fetched_at: float


_cache: dict[tuple[str, str], CacheEntry] = {}


# ============================================================
# RATE LIMIT / QUOTA STATE
# ============================================================

_request_times: list[float] = []

# One lock controls access to the rolling request window.
_rate_lock = asyncio.Lock()

# One lock controls daily quota state.
_quota_lock = asyncio.Lock()

_api_credits_left: Optional[int] = None

_quota_state = {
    "date": "",
    "requests": 0,
}


# ============================================================
# QUOTA HELPERS
# ============================================================

def _utc_date() -> str:
    """Return today's UTC date as YYYY-MM-DD."""
    return datetime.now(timezone.utc).date().isoformat()


def _load_quota_state() -> None:
    """
    Load today's persisted Twelve Data request count.

    Failure to read the file is non-fatal.
    """

    global _quota_state

    today = _utc_date()

    if not QUOTA_STATE_FILE.exists():
        _quota_state = {
            "date": today,
            "requests": 0,
        }
        return

    try:
        with QUOTA_STATE_FILE.open(
            "r",
            encoding="utf-8",
        ) as file:
            state = json.load(file)

        if state.get("date") != today:
            _quota_state = {
                "date": today,
                "requests": 0,
            }
            return

        requests = int(
            state.get(
                "requests",
                0,
            )
        )

        _quota_state = {
            "date": today,
            "requests": max(
                requests,
                0,
            ),
        }

    except Exception as exc:
        logger.warning(
            "Could not load Twelve Data quota state: %s",
            exc,
        )

        _quota_state = {
            "date": today,
            "requests": 0,
        }


def _save_quota_state() -> None:
    """Persist the current daily request counter."""

    try:
        temporary_file = QUOTA_STATE_FILE.with_suffix(
            ".tmp"
        )

        with temporary_file.open(
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                _quota_state,
                file,
                indent=2,
            )

        temporary_file.replace(
            QUOTA_STATE_FILE
        )

    except Exception as exc:
        logger.warning(
            "Could not save Twelve Data quota state: %s",
            exc,
        )


def _reset_daily_counter_if_needed() -> None:
    """Reset the local counter when UTC date changes."""

    today = _utc_date()

    if _quota_state.get("date") != today:
        _quota_state["date"] = today
        _quota_state["requests"] = 0
        _save_quota_state()


def _can_make_request() -> bool:
    """
    Return whether another Twelve Data request is allowed
    under our local safety budget.
    """

    _reset_daily_counter_if_needed()

    return (
        _quota_state["requests"]
        < DAILY_SAFE_BUDGET
    )


def _record_request() -> None:
    """Record one actual Twelve Data API request."""

    _reset_daily_counter_if_needed()

    _quota_state["requests"] += 1

    _save_quota_state()


def get_quota_stats() -> dict:
    """
    Return current local Twelve Data quota information.
    """

    _reset_daily_counter_if_needed()

    used = int(
        _quota_state.get(
            "requests",
            0,
        )
    )

    return {
        "date": _quota_state.get(
            "date",
            _utc_date(),
        ),
        "requests_used": used,
        "daily_limit": DAILY_CREDIT_LIMIT,
        "safe_budget": DAILY_SAFE_BUDGET,
        "requests_remaining_safe": max(
            DAILY_SAFE_BUDGET - used,
            0,
        ),
        "requests_remaining_absolute": max(
            DAILY_CREDIT_LIMIT - used,
            0,
        ),
        "api_credits_left": _api_credits_left,
        "per_minute_limit": MAX_PER_MINUTE,
    }


# ============================================================
# CACHE HELPERS
# ============================================================

def _cache_ttl(interval: str) -> float:
    """
    Return cache TTL for a timeframe.

    Unknown intervals receive a conservative 30-minute TTL.
    """

    return float(
        CACHE_TTL.get(
            str(interval),
            30 * 60,
        )
    )


def _cache_key(
    symbol: str,
    interval: str,
) -> tuple[str, str]:

    return (
        str(symbol).strip().upper(),
        str(interval).strip(),
    )


def _is_cache_fresh(
    symbol: str,
    interval: str,
) -> bool:

    key = _cache_key(
        symbol,
        interval,
    )

    entry = _cache.get(key)

    if entry is None:
        return False

    age = (
        time.monotonic()
        - entry.fetched_at
    )

    return age < _cache_ttl(interval)


def _get_cached(
    symbol: str,
    interval: str,
) -> Optional[pd.DataFrame]:

    key = _cache_key(
        symbol,
        interval,
    )

    entry = _cache.get(key)

    if entry is None:
        return None

    return entry.dataframe.copy()


def _get_stale_cached(
    symbol: str,
    interval: str,
) -> Optional[pd.DataFrame]:

    key = _cache_key(
        symbol,
        interval,
    )

    entry = _cache.get(key)

    if entry is None:
        return None

    return entry.dataframe.copy()


def _store_cache(
    symbol: str,
    interval: str,
    dataframe: pd.DataFrame,
) -> None:

    key = _cache_key(
        symbol,
        interval,
    )

    _cache[key] = CacheEntry(
        dataframe=dataframe.copy(),
        fetched_at=time.monotonic(),
    )


def clear_cache() -> None:
    """Clear the entire in-memory market-data cache."""

    _cache.clear()

    logger.info(
        "Twelve Data market-data cache cleared."
    )


def clear_pair_cache(
    pair: str,
) -> None:
    """Clear cached data for one pair."""

    normalized = str(pair).strip().upper()

    keys_to_remove = [
        key
        for key in _cache
        if key[0] == normalized
    ]

    for key in keys_to_remove:
        _cache.pop(
            key,
            None,
        )

    logger.info(
        "Cleared Twelve Data cache for %s.",
        normalized,
    )


def get_cache_stats() -> dict:
    """
    Return cache statistics for diagnostics.
    """

    now = time.monotonic()

    entries = []

    fresh_count = 0
    stale_count = 0

    for (
        symbol,
        interval,
    ), entry in _cache.items():

        age = max(
            now - entry.fetched_at,
            0,
        )

        ttl = _cache_ttl(interval)

        fresh = age < ttl

        if fresh:
            fresh_count += 1
        else:
            stale_count += 1

        entries.append(
            {
                "symbol": symbol,
                "interval": interval,
                "age_seconds": round(
                    age,
                    2,
                ),
                "ttl_seconds": ttl,
                "fresh": fresh,
                "candles": len(
                    entry.dataframe
                ),
            }
        )

    return {
        "entries": len(entries),
        "fresh_entries": fresh_count,
        "stale_entries": stale_count,
        "items": entries,
    }


# ============================================================
# RATE LIMIT
# ============================================================

async def _throttle() -> None:
    """
    Acquire permission for exactly one Twelve Data request.

    At most MAX_PER_MINUTE requests are released during any
    rolling 60-second window.

    Unlike the previous implementation, callers are not allowed
    to pile up uncontrolled API requests. The queue is handled
    sequentially by fetch_multiple_pairs().
    """

    while True:

        async with _rate_lock:

            now = time.monotonic()

            # Remove timestamps older than 60 seconds.
            while (
                _request_times
                and now - _request_times[0] >= 60
            ):
                _request_times.pop(0)

            if len(_request_times) < MAX_PER_MINUTE:

                _request_times.append(now)

                return

            wait = (
                60
                - (
                    now
                    - _request_times[0]
                )
                + 0.5
            )

        logger.info(
            "Twelve Data rate limit reached. "
            "Waiting %.1fs before next request.",
            wait,
        )

        await asyncio.sleep(
            max(
                wait,
                0.1,
            )
        )


# ============================================================
# RESPONSE / DATA VALIDATION
# ============================================================

def _extract_credit_header(
    headers,
) -> None:
    """
    Read Twelve Data's remaining-credit header when available.
    """

    global _api_credits_left

    value = headers.get(
        "api-credits-left"
    )

    if value is None:
        return

    try:
        _api_credits_left = int(value)

    except (
        TypeError,
        ValueError,
    ):
        pass


def _validate_dataframe(
    symbol: str,
    interval: str,
    dataframe: pd.DataFrame,
) -> Optional[pd.DataFrame]:
    """
    Validate and normalize OHLCV data.
    """

    if dataframe.empty:

        logger.warning(
            "%s %s returned empty data.",
            symbol,
            interval,
        )

        return None

    required_columns = [
        "open",
        "high",
        "low",
        "close",
    ]

    for column in required_columns:

        if column not in dataframe.columns:

            logger.warning(
                "%s %s missing column %s.",
                symbol,
                interval,
                column,
            )

            return None

        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    if "volume" in dataframe.columns:

        dataframe["volume"] = pd.to_numeric(
            dataframe["volume"],
            errors="coerce",
        ).fillna(0)

    else:

        dataframe["volume"] = 0.0

    dataframe = dataframe.dropna(
        subset=required_columns
    )

    if "datetime" in dataframe.columns:

        dataframe["datetime"] = pd.to_datetime(
            dataframe["datetime"],
            errors="coerce",
        )

        dataframe = dataframe.dropna(
            subset=["datetime"]
        )

        dataframe = dataframe.sort_values(
            "datetime"
        )

    dataframe = dataframe.reset_index(
        drop=True
    )

    if len(dataframe) < 50:

        logger.warning(
            "%s %s only returned %s candles.",
            symbol,
            interval,
            len(dataframe),
        )

        return None

    return dataframe


# ============================================================
# FETCH ONE
# ============================================================

async def _fetch_one(
    session: aiohttp.ClientSession,
    symbol: str,
    interval: str,
) -> tuple:

    symbol = str(symbol).strip()
    interval = str(interval).strip()

    # --------------------------------------------------------
    # FRESH CACHE
    # --------------------------------------------------------

    if _is_cache_fresh(
        symbol,
        interval,
    ):

        cached = _get_cached(
            symbol,
            interval,
        )

        if cached is not None:

            logger.debug(
                "Cache hit: %s %s.",
                symbol,
                interval,
            )

            return (
                symbol,
                interval,
                cached,
            )

    # --------------------------------------------------------
    # DAILY QUOTA GUARD
    # --------------------------------------------------------

    async with _quota_lock:

        if not _can_make_request():

            logger.warning(
                "Twelve Data daily safe budget reached "
                "(%s/%s). Using cache if available: %s %s.",
                _quota_state["requests"],
                DAILY_SAFE_BUDGET,
                symbol,
                interval,
            )

            return (
                symbol,
                interval,
                _get_stale_cached(
                    symbol,
                    interval,
                ),
            )

    # --------------------------------------------------------
    # RATE LIMIT
    # --------------------------------------------------------

    await _throttle()

    # --------------------------------------------------------
    # Re-check daily quota after waiting.
    # --------------------------------------------------------

    async with _quota_lock:

        if not _can_make_request():

            logger.warning(
                "Twelve Data safe budget became exhausted "
                "while waiting. Using cache if available: "
                "%s %s.",
                symbol,
                interval,
            )

            return (
                symbol,
                interval,
                _get_stale_cached(
                    symbol,
                    interval,
                ),
            )

        # Count the request only after it has been authorized.
        _record_request()

    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": OUTPUT_SIZE,
        "apikey": TWELVEDATA_API_KEY,
        "format": "JSON",
    }

    try:

        async with session.get(
            f"{BASE_URL}/time_series",
            params=params,
            timeout=aiohttp.ClientTimeout(
                total=20
            ),
        ) as response:

            _extract_credit_header(
                response.headers
            )

            # ------------------------------------------------
            # RATE LIMIT
            # ------------------------------------------------

            if response.status == 429:

                logger.warning(
                    "%s %s HTTP 429 from Twelve Data.",
                    symbol,
                    interval,
                )

                return (
                    symbol,
                    interval,
                    _get_stale_cached(
                        symbol,
                        interval,
                    ),
                )

            # ------------------------------------------------
            # OTHER HTTP ERRORS
            # ------------------------------------------------

            if response.status != 200:

                logger.warning(
                    "%s %s HTTP %s.",
                    symbol,
                    interval,
                    response.status,
                )

                return (
                    symbol,
                    interval,
                    _get_stale_cached(
                        symbol,
                        interval,
                    ),
                )

            # ------------------------------------------------
            # JSON
            # ------------------------------------------------

            try:

                data = await response.json()

            except Exception as exc:

                logger.warning(
                    "%s %s invalid JSON response: %s",
                    symbol,
                    interval,
                    exc,
                )

                return (
                    symbol,
                    interval,
                    _get_stale_cached(
                        symbol,
                        interval,
                    ),
                )

            # ------------------------------------------------
            # TWELVE DATA API ERROR
            # ------------------------------------------------

            if (
                data.get("status") == "error"
                or "values" not in data
            ):

                message = data.get(
                    "message",
                    "No values",
                )

                logger.warning(
                    "%s %s Twelve Data error: %s",
                    symbol,
                    interval,
                    message,
                )

                return (
                    symbol,
                    interval,
                    _get_stale_cached(
                        symbol,
                        interval,
                    ),
                )

            # ------------------------------------------------
            # DATAFRAME
            # ------------------------------------------------

            dataframe = pd.DataFrame(
                data["values"]
            )

            dataframe = _validate_dataframe(
                symbol,
                interval,
                dataframe,
            )

            if dataframe is None:

                return (
                    symbol,
                    interval,
                    _get_stale_cached(
                        symbol,
                        interval,
                    ),
                )

            # ------------------------------------------------
            # STORE CACHE
            # ------------------------------------------------

            _store_cache(
                symbol,
                interval,
                dataframe,
            )

            logger.debug(
                "Fetched and cached: %s %s (%s candles).",
                symbol,
                interval,
                len(dataframe),
            )

            return (
                symbol,
                interval,
                dataframe,
            )

    except asyncio.CancelledError:

        raise

    except (
        aiohttp.ClientError,
        asyncio.TimeoutError,
    ) as exc:

        logger.warning(
            "Network error fetching %s %s: %s",
            symbol,
            interval,
            exc,
        )

        return (
            symbol,
            interval,
            _get_stale_cached(
                symbol,
                interval,
            ),
        )

    except Exception as exc:

        logger.warning(
            "Fetch error %s %s: %s",
            symbol,
            interval,
            exc,
        )

        return (
            symbol,
            interval,
            _get_stale_cached(
                symbol,
                interval,
            ),
        )


# ============================================================
# FETCH MULTIPLE PAIRS
# ============================================================

async def fetch_multiple_pairs(
    pairs: list[str],
) -> dict:
    """
    Fetch market data for multiple pairs.

    Cached data is reused whenever it is still fresh.

    Only missing/stale data generates API requests.

    IMPORTANT:
        Requests are deliberately processed ONE AT A TIME.

    This prevents 20 simultaneous coroutines from competing
    for Twelve Data's 8-requests-per-minute limit.

    A cold refresh of 20 items may therefore take a few minutes,
    but it is stable and avoids repeated 429/queue-full errors.
    """

    pairs = list(
        dict.fromkeys(
            str(pair).strip()
            for pair in pairs
            if pair
        )
    )

    if not pairs:
        return {}

    # --------------------------------------------------------
    # Determine what actually needs refreshing.
    # --------------------------------------------------------

    tasks: list[
        tuple[str, str]
    ] = []

    results: dict[
        str,
        dict,
    ] = {
        pair: {}
        for pair in pairs
    }

    for pair in pairs:

        for timeframe in TIMEFRAMES:

            if _is_cache_fresh(
                pair,
                timeframe,
            ):

                cached = _get_cached(
                    pair,
                    timeframe,
                )

                if cached is not None:

                    results[pair][
                        timeframe
                    ] = cached

                    continue

            tasks.append(
                (
                    pair,
                    timeframe,
                )
            )

    # --------------------------------------------------------
    # Nothing needs refreshing.
    # --------------------------------------------------------

    if not tasks:

        logger.info(
            "All requested market data served from cache "
            "for %s pair(s).",
            len(pairs),
        )

        return {
            pair: timeframes
            for pair, timeframes in results.items()
            if all(
                timeframe in timeframes
                for timeframe in TIMEFRAMES
            )
        }

    logger.info(
        "Refreshing %s market-data request(s) "
        "for %s pair(s).",
        len(tasks),
        len(pairs),
    )

    timeout = aiohttp.ClientTimeout(
        total=20
    )

    connector = aiohttp.TCPConnector(
        limit=1,
        limit_per_host=1,
    )

    async with aiohttp.ClientSession(
        timeout=timeout,
        connector=connector,
    ) as session:

        # ----------------------------------------------------
        # IMPORTANT:
        # Sequential queue.
        #
        # Do NOT use asyncio.gather() here.
        # ----------------------------------------------------

        for index, (
            pair,
            timeframe,
        ) in enumerate(tasks, start=1):

            logger.info(
                "Market-data request %s/%s: %s %s",
                index,
                len(tasks),
                pair,
                timeframe,
            )

            try:

                response = await _fetch_one(
                    session,
                    pair,
                    timeframe,
                )

            except asyncio.CancelledError:

                raise

            except Exception as exc:

                logger.warning(
                    "Market-data task failed for %s %s: %s",
                    pair,
                    timeframe,
                    exc,
                )

                continue

            (
                symbol,
                interval,
                dataframe,
            ) = response

            if dataframe is not None:

                results.setdefault(
                    symbol,
                    {},
                )[interval] = dataframe

    # --------------------------------------------------------
    # Return only complete pairs.
    # --------------------------------------------------------

    final = {
        pair: timeframes
        for pair, timeframes in results.items()
        if all(
            timeframe in timeframes
            for timeframe in TIMEFRAMES
        )
    }

    logger.info(
        "Market data ready: %s/%s complete pair(s).",
        len(final),
        len(pairs),
    )

    return final


# ============================================================
# CACHE WARMING
# ============================================================

async def warm_cache(
    pairs: list[str],
) -> dict:
    """
    Explicitly warm the market-data cache.

    This simply delegates to fetch_multiple_pairs().
    """

    return await fetch_multiple_pairs(
        pairs
    )


# ============================================================
# MODULE STARTUP
# ============================================================

_load_quota_state()