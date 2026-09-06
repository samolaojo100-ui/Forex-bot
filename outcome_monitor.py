"""
TrendGuard AI — Outcome Monitor

Pipeline:

    ACTIVE QUALIFIED SIGNAL
             ↓
       current market price
             ↓
       TP / SL evaluation
             ↓
      PostgreSQL outcome

IMPORTANT:

This module DOES NOT execute trades.

It only records theoretical outcomes.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

import aiohttp

from config import TWELVEDATA_API_KEY

from db import (
    get_active_outcomes,
    update_outcome,
)


logger = logging.getLogger(__name__)


BASE_URL = "https://api.twelvedata.com"

PRICE_MAX_PER_MINUTE = 8

_price_request_times: list[float] = []

_price_rate_lock = asyncio.Lock()


# ============================================================
# PRICE THROTTLE
# ============================================================

async def _price_throttle():

    async with _price_rate_lock:

        while True:

            now = time.monotonic()

            while (
                _price_request_times
                and now - _price_request_times[0] >= 60
            ):

                _price_request_times.pop(0)

            if (
                len(_price_request_times)
                < PRICE_MAX_PER_MINUTE
            ):

                _price_request_times.append(
                    time.monotonic()
                )

                return

            wait = (
                60
                - (
                    now
                    - _price_request_times[0]
                )
                + 0.5
            )

            logger.info(
                "Price API rate limit reached. "
                "Waiting %.1fs.",
                wait,
            )

            await asyncio.sleep(
                max(wait, 0)
            )


# ============================================================
# CURRENT PRICE
# ============================================================

async def fetch_current_price(
    session: aiohttp.ClientSession,
    symbol: str,
):

    params = {
        "symbol": symbol,
        "apikey": TWELVEDATA_API_KEY,
    }

    try:

        await _price_throttle()

        async with session.get(
            f"{BASE_URL}/price",
            params=params,
            timeout=aiohttp.ClientTimeout(
                total=10
            ),
        ) as response:

            if response.status != 200:

                logger.warning(
                    "Price HTTP %s for %s",
                    response.status,
                    symbol,
                )

                return None

            data = await response.json()

            if data.get("status") == "error":

                logger.warning(
                    "Price error for %s: %s",
                    symbol,
                    data.get("message"),
                )

                return None

            price = data.get(
                "price"
            )

            if price is None:

                return None

            return float(price)

    except asyncio.CancelledError:

        raise

    except Exception as exc:

        logger.warning(
            "Failed to fetch price for %s: %s",
            symbol,
            exc,
        )

        return None


# ============================================================
# DIRECTION
# ============================================================

def _is_buy(
    direction: str,
) -> bool:

    return (
        str(direction)
        .upper()
        .strip()
        == "BUY"
    )


def _is_sell(
    direction: str,
) -> bool:

    return (
        str(direction)
        .upper()
        .strip()
        == "SELL"
    )


# ============================================================
# OUTCOME EVALUATION
# ============================================================

def evaluate_outcome(
    outcome: dict,
    current_price: float,
):

    direction = str(
        outcome.get(
            "direction",
            "",
        )
    ).upper()

    entry = float(
        outcome["entry"]
    )

    sl = float(
        outcome["sl"]
    )

    tp1 = float(
        outcome["tp1"]
    )

    tp2 = float(
        outcome["tp2"]
    )

    tp3 = float(
        outcome["tp3"]
    )

    tp1_hit = bool(
        outcome.get(
            "tp1_hit",
            False,
        )
    )

    tp2_hit = bool(
        outcome.get(
            "tp2_hit",
            False,
        )
    )

    tp3_hit = bool(
        outcome.get(
            "tp3_hit",
            False,
        )
    )

    if direction == "BUY":

        sl_crossed = (
            current_price <= sl
        )

        tp1_crossed = (
            current_price >= tp1
        )

        tp2_crossed = (
            current_price >= tp2
        )

        tp3_crossed = (
            current_price >= tp3
        )

    elif direction == "SELL":

        sl_crossed = (
            current_price >= sl
        )

        tp1_crossed = (
            current_price <= tp1
        )

        tp2_crossed = (
            current_price <= tp2
        )

        tp3_crossed = (
            current_price <= tp3
        )

    else:

        return {
            "action": "INVALID",
            "reason": (
                f"Unknown direction: "
                f"{direction}"
            ),
        }

    # --------------------------------------------------------
    # AMBIGUOUS
    # --------------------------------------------------------

    if sl_crossed and (
        tp1_crossed
        or tp2_crossed
        or tp3_crossed
    ):

        return {
            "action": "AMBIGUOUS",
            "price": current_price,
            "reason": (
                "Current polling price "
                "crossed both SL and TP zones."
            ),
        }

    # --------------------------------------------------------
    # SL
    # --------------------------------------------------------

    if sl_crossed:

        return {
            "action": "SL",
            "price": current_price,
        }

    # --------------------------------------------------------
    # TP3
    # --------------------------------------------------------

    if (
        tp3_crossed
        and not tp3_hit
    ):

        return {
            "action": "TP3",
            "price": current_price,
        }

    # --------------------------------------------------------
    # TP2
    # --------------------------------------------------------

    if (
        tp2_crossed
        and not tp2_hit
    ):

        return {
            "action": "TP2",
            "price": current_price,
        }

    # --------------------------------------------------------
    # TP1
    # --------------------------------------------------------

    if (
        tp1_crossed
        and not tp1_hit
    ):

        return {
            "action": "TP1",
            "price": current_price,
        }

    return {
        "action": "NONE",
        "price": current_price,
    }


# ============================================================
# R MULTIPLE
# ============================================================

def calculate_r(
    direction: str,
    entry: float,
    sl: float,
    exit_price: float,
) -> float:

    direction = str(
        direction
    ).upper()

    risk_distance = abs(
        entry - sl
    )

    if risk_distance <= 0:

        return 0.0

    if direction == "BUY":

        reward = (
            exit_price - entry
        )

    elif direction == "SELL":

        reward = (
            entry - exit_price
        )

    else:

        return 0.0

    return reward / risk_distance


# ============================================================
# PROCESS ONE
# ============================================================

async def process_outcome(
    session: aiohttp.ClientSession,
    outcome: dict,
):

    outcome_id = outcome["id"]

    pair = outcome["pair"]

    current_price = await fetch_current_price(
        session,
        pair,
    )

    if current_price is None:

        return

    evaluation = evaluate_outcome(
        outcome,
        current_price,
    )

    action = evaluation[
        "action"
    ]

    # --------------------------------------------------------
    # NOTHING
    # --------------------------------------------------------

    if action == "NONE":

        await update_outcome(
            outcome_id,
            last_price=current_price,
        )

        return

    # --------------------------------------------------------
    # AMBIGUOUS
    # --------------------------------------------------------

    if action == "AMBIGUOUS":

        logger.warning(
            "Ambiguous outcome: %s | price=%s",
            pair,
            current_price,
        )

        await update_outcome(
            outcome_id,
            last_price=current_price,
        )

        return

    # --------------------------------------------------------
    # INVALID
    # --------------------------------------------------------

    if action == "INVALID":

        logger.error(
            "Invalid outcome: %s | %s",
            pair,
            evaluation.get(
                "reason"
            ),
        )

        return

    now = datetime.now(
        timezone.utc
    )

    # --------------------------------------------------------
    # TP1
    # --------------------------------------------------------

    if action == "TP1":

        await update_outcome(
            outcome_id,
            tp1_hit=True,
            tp1_at=now,
            last_price=current_price,
        )

        logger.info(
            "🎯 TP1 hit: %s @ %s",
            pair,
            current_price,
        )

        return

    # --------------------------------------------------------
    # TP2
    # --------------------------------------------------------

    if action == "TP2":

        await update_outcome(
            outcome_id,
            tp1_hit=True,
            tp2_hit=True,
            tp2_at=now,
            last_price=current_price,
        )

        logger.info(
            "🎯 TP2 hit: %s @ %s",
            pair,
            current_price,
        )

        return

    # --------------------------------------------------------
    # TP3
    # --------------------------------------------------------

    if action == "TP3":

        realized_r = calculate_r(
            outcome["direction"],
            float(
                outcome["entry"]
            ),
            float(
                outcome["sl"]
            ),
            current_price,
        )

        await update_outcome(
            outcome_id,
            status="CLOSED",
            outcome="WIN",
            tp1_hit=True,
            tp2_hit=True,
            tp3_hit=True,
            tp3_at=now,
            exit_price=current_price,
            realized_r=realized_r,
            last_price=current_price,
            closed_at=now,
        )

        logger.info(
            "🏆 TP3 / WIN: %s @ %s | %.2fR",
            pair,
            current_price,
            realized_r,
        )

        return

    # --------------------------------------------------------
    # SL
    # --------------------------------------------------------

    if action == "SL":

        realized_r = calculate_r(
            outcome["direction"],
            float(
                outcome["entry"]
            ),
            float(
                outcome["sl"]
            ),
            current_price,
        )

        await update_outcome(
            outcome_id,
            status="CLOSED",
            outcome="LOSS",
            exit_price=current_price,
            realized_r=realized_r,
            last_price=current_price,
            closed_at=now,
        )

        logger.info(
            "🛑 SL / LOSS: %s @ %s | %.2fR",
            pair,
            current_price,
            realized_r,
        )


# ============================================================
# MONITOR CYCLE
# ============================================================

async def monitor_outcomes():

    outcomes = await get_active_outcomes()

    if not outcomes:

        logger.info(
            "Outcome monitor: no active outcomes."
        )

        return

    logger.info(
        "Outcome monitor checking %s "
        "active outcome(s).",
        len(outcomes),
    )

    async with aiohttp.ClientSession() as session:

        for outcome in outcomes:

            try:

                await process_outcome(
                    session,
                    outcome,
                )

            except asyncio.CancelledError:

                raise

            except Exception as exc:

                logger.exception(
                    "Outcome monitor failed for %s: %s",
                    outcome.get(
                        "pair"
                    ),
                    exc,
                )


# ============================================================
# COMPATIBILITY
# ============================================================

async def outcome_monitor_scan():

    await monitor_outcomes()