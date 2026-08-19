from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
from pathlib import Path
from typing import Iterable, Optional

import aiohttp
import pandas as pd

from config import (
    TIMEFRAMES,
    TWELVEDATA_API_KEY,
)


logger = logging.getLogger(__name__)


# ============================================================
# TWELVEDATA
# ============================================================

BASE_URL = "https://api.twelvedata.com"

MAX_PER_MINUTE = 8

OUTPUT_SIZE = 100


# ============================================================
# PERSISTENT CACHE
# ============================================================

CACHE_DIR = Path(
    os.getenv(
        "MARKET_CACHE_DIR",
        ".market_cache",
    )
)

CACHE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# IN-MEMORY CACHE
# ============================================================

_CACHE: dict[
    tuple[str, str],
    dict,
] = {}

_CACHE_LOCK = asyncio.Lock()


# ============================================================
# CACHE TTL
# ============================================================

CACHE_TTLS = {
    "15min": 300.0,
    "1h": 900.0,
    "4h": 1800.0,
    "1day": 3600.0,
}


# ============================================================
# API RATE LIMIT
# ============================================================

_request_times: list[float] = []

_rate_lock = asyncio.Lock()


# ============================================================
# HELPERS
# ============================================================

def _cache_ttl(
    interval: str,
) -> float:

    return CACHE_TTLS.get(
        interval,
        300.0,
    )


def _copy_df(
    df: pd.DataFrame,
) -> pd.DataFrame:

    return df.copy(
        deep=True
    )


def _cache_key(
    symbol: str,
    interval: str,
) -> str:

    raw = (
        f"{symbol.strip().upper()}"
        f"::{interval.strip()}"
    )

    digest = hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()[:24]

    return digest


def _cache_paths(
    symbol: str,
    interval: str,
) -> tuple[Path, Path]:

    key = _cache_key(
        symbol,
        interval,
    )

    data_path = (
        CACHE_DIR
        / f"{key}.pkl"
    )

    metadata_path = (
        CACHE_DIR
        / f"{key}.json"
    )

    return (
        data_path,
        metadata_path,
    )


# ============================================================
# RATE LIMITER
# ============================================================

async def _throttle() -> None:
    """
    Respect TwelveData's per-minute API limit.

    Cache hits never consume credits.
    """

    async with _rate_lock:

        while True:

            now = time.monotonic()

            while (
                _request_times
                and
                now - _request_times[0]
                >= 60.0
            ):

                _request_times.pop(
                    0
                )

            if (
                len(_request_times)
                < MAX_PER_MINUTE
            ):

                _request_times.append(
                    now
                )

                return

            wait = (
                60.0
                - (
                    now
                    - _request_times[0]
                )
                + 0.25
            )

            logger.info(
                "Rate limit: "
                "waiting %.1fs",
                max(
                    wait,
                    0.0,
                ),
            )

            await asyncio.sleep(
                max(
                    wait,
                    0.0,
                )
            )


# ============================================================
# DISK CACHE READ
# ============================================================

async def _get_disk_cached(
    symbol: str,
    interval: str,
) -> Optional[pd.DataFrame]:

    data_path, metadata_path = (
        _cache_paths(
            symbol,
            interval,
        )
    )

    if not data_path.exists():
        return None

    try:

        age = (
            time.time()
            - data_path.stat().st_mtime
        )

        if age > _cache_ttl(
            interval
        ):

            return None

        df = pd.read_pickle(
            data_path
        )

        if not isinstance(
            df,
            pd.DataFrame,
        ):

            return None

        if metadata_path.exists():

            try:

                with metadata_path.open(
                    "r",
                    encoding="utf-8",
                ) as handle:

                    metadata = json.load(
                        handle
                    )

                logger.debug(
                    "Persistent cache hit: "
                    "%s %s fetched_at=%s",
                    symbol,
                    interval,
                    metadata.get(
                        "fetched_at"
                    ),
                )

            except Exception:
                pass

        return _copy_df(
            df
        )

    except Exception as exc:

        logger.warning(
            "Persistent cache read failed "
            "%s %s: %s",
            symbol,
            interval,
            exc,
        )

        return None


# ============================================================
# DISK CACHE WRITE
# ============================================================

async def _set_disk_cached(
    symbol: str,
    interval: str,
    df: pd.DataFrame,
) -> None:

    data_path, metadata_path = (
        _cache_paths(
            symbol,
            interval,
        )
    )

    temp_data_path = (
        data_path.with_suffix(
            ".tmp.pkl"
        )
    )

    temp_metadata_path = (
        metadata_path.with_suffix(
            ".tmp.json"
        )
    )

    try:

        _copy_df(
            df
        ).to_pickle(
            temp_data_path
        )

        metadata = {
            "symbol": symbol,
            "interval": interval,
            "fetched_at": time.time(),
            "rows": len(df),
        }

        with temp_metadata_path.open(
            "w",
            encoding="utf-8",
        ) as handle:

            json.dump(
                metadata,
                handle,
                indent=2,
            )

        temp_data_path.replace(
            data_path
        )

        temp_metadata_path.replace(
            metadata_path
        )

    except Exception as exc:

        logger.warning(
            "Persistent cache write failed "
            "%s %s: %s",
            symbol,
            interval,
            exc,
        )

        try:

            if temp_data_path.exists():
                temp_data_path.unlink()

        except Exception:
            pass

        try:

            if temp_metadata_path.exists():
                temp_metadata_path.unlink()

        except Exception:
            pass


# ============================================================
# MEMORY CACHE READ
# ============================================================

async def _get_cached(
    symbol: str,
    interval: str,
) -> Optional[pd.DataFrame]:

    key = (
        symbol,
        interval,
    )

    async with _CACHE_LOCK:

        item = _CACHE.get(
            key
        )

        if item:

            age = (
                time.monotonic()
                - float(
                    item[
                        "fetched_at"
                    ]
                )
            )

            if (
                age
                <= _cache_ttl(
                    interval
                )
            ):

                logger.debug(
                    "Memory cache hit: "
                    "%s %s",
                    symbol,
                    interval,
                )

                return _copy_df(
                    item[
                        "df"
                    ]
                )

            _CACHE.pop(
                key,
                None,
            )

    # Persistent cache fallback.
    disk_df = await _get_disk_cached(
        symbol,
        interval,
    )

    if disk_df is None:
        return None

    async with _CACHE_LOCK:

        _CACHE[key] = {
            "df": _copy_df(
                disk_df
            ),
            "fetched_at": (
                time.monotonic()
            ),
        }

    return disk_df


# ============================================================
# MEMORY CACHE WRITE
# ============================================================

async def _set_cached(
    symbol: str,
    interval: str,
    df: pd.DataFrame,
) -> None:

    async with _CACHE_LOCK:

        _CACHE[
            (
                symbol,
                interval,
            )
        ] = {
            "df": _copy_df(
                df
            ),
            "fetched_at": (
                time.monotonic()
            ),
        }

    await _set_disk_cached(
        symbol,
        interval,
        df,
    )


# ============================================================
# CLEAR CACHE
# ============================================================

async def clear_cache(
    persistent: bool = False,
) -> None:

    async with _CACHE_LOCK:
        _CACHE.clear()

    if not persistent:
        return

    for path in CACHE_DIR.glob("*"):

        try:

            if path.is_file():
                path.unlink()

        except Exception as exc:

            logger.warning(
                "Could not remove cache file "
                "%s: %s",
                path,
                exc,
            )


# ============================================================
# FETCH ONE
# ============================================================

async def _fetch_one(
    session: aiohttp.ClientSession,
    symbol: str,
    interval: str,
):
    """
    Returns:
        symbol,
        interval,
        dataframe_or_none,
        cache_hit
    """

    # --------------------------------------------------------
    # CACHE FIRST
    # --------------------------------------------------------

    cached = await _get_cached(
        symbol,
        interval,
    )

    if cached is not None:

        return (
            symbol,
            interval,
            cached,
            True,
        )

    # --------------------------------------------------------
    # API REQUEST
    # --------------------------------------------------------

    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": OUTPUT_SIZE,
        "apikey": TWELVEDATA_API_KEY,
        "format": "JSON",
    }

    try:

        await _throttle()

        async with session.get(
            f"{BASE_URL}/time_series",
            params=params,
            timeout=aiohttp.ClientTimeout(
                total=15
            ),
        ) as response:

            data = await response.json()

        if (
            data.get("status")
            == "error"
            or
            "values"
            not in data
        ):

            logger.warning(
                "%s %s: %s",
                symbol,
                interval,
                data.get(
                    "message",
                    "no values",
                ),
            )

            return (
                symbol,
                interval,
                None,
                False,
            )

        df = pd.DataFrame(
            data["values"]
        )

        # ----------------------------------------------------
        # Numeric OHLC
        # ----------------------------------------------------

        for column in (
            "open",
            "high",
            "low",
            "close",
        ):

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce",
            )

        # ----------------------------------------------------
        # Volume
        # ----------------------------------------------------

        if "volume" in df.columns:

            df["volume"] = (
                pd.to_numeric(
                    df["volume"],
                    errors="coerce",
                )
                .fillna(0)
            )

        else:

            df["volume"] = 0

        # ----------------------------------------------------
        # Clean
        # ----------------------------------------------------

        df = df.dropna(
            subset=[
                "open",
                "high",
                "low",
                "close",
            ]
        )

        df = (
            df.sort_values(
                "datetime"
            )
            .reset_index(
                drop=True
            )
        )

        if len(df) < 50:

            logger.warning(
                "%s %s: only %s candles",
                symbol,
                interval,
                len(df),
            )

            return (
                symbol,
                interval,
                None,
                False,
            )

        # ----------------------------------------------------
        # Persist
        # ----------------------------------------------------

        await _set_cached(
            symbol,
            interval,
            df,
        )

        return (
            symbol,
            interval,
            df,
            False,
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
            None,
            False,
        )


# ============================================================
# FETCH MULTIPLE PAIRS
# ============================================================

async def fetch_multiple_pairs(
    pairs: Iterable[str],
    timeframes: Optional[
        Iterable[str]
    ] = None,
) -> dict:
    """
    Fetch market data using memory and persistent cache.

    Cache hits do not consume TwelveData credits.
    """

    pairs = list(
        dict.fromkeys(
            str(pair).strip()
            for pair in pairs
            if str(pair).strip()
        )
    )

    frames = (
        list(timeframes)
        if timeframes is not None
        else list(TIMEFRAMES)
    )

    frames = [
        str(frame)
        for frame in frames
    ]

    if not pairs or not frames:
        return {}

    results = {
        pair: {}
        for pair in pairs
    }

    cache_hits = 0
    fresh_fetches = 0

    async with aiohttp.ClientSession() as session:

        responses = await asyncio.gather(
            *(
                _fetch_one(
                    session,
                    pair,
                    frame,
                )
                for pair in pairs
                for frame in frames
            )
        )

    for (
        symbol,
        interval,
        df,
        cache_hit,
    ) in responses:

        if df is None:
            continue

        results[
            symbol
        ][
            interval
        ] = df

        if cache_hit:
            cache_hits += 1
        else:
            fresh_fetches += 1

    final = {
        pair: frames_map
        for pair, frames_map in results.items()
        if all(
            frame in frames_map
            for frame in frames
        )
    }

    logger.info(
        "✅ Market data: %s/%s pairs, "
        "%s fresh, %s cache hits, "
        "frames=%s",
        len(final),
        len(pairs),
        fresh_fetches,
        cache_hits,
        ",".join(frames),
    )

    return final