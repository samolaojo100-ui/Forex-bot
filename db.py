"""
TrendGuard AI — PostgreSQL Database

Stores:

    signals_log
    signal_outcomes
    automation_settings
    automated_decisions
    automated_executions

IMPORTANT:
    Database only.
    Live order placement itself lives in execution/mt5_validator.py
    and execution/execution_manager.py — this module only persists
    settings, counters, and an audit trail.
"""

from __future__ import annotations

import logging
import os

import asyncpg

from dotenv import load_dotenv


load_dotenv()

logger = logging.getLogger(__name__)

_pool = None


# ============================================================
# CONNECTION POOL
# ============================================================

async def get_pool():

    global _pool

    if _pool is None:

        database_url = os.getenv(
            "DATABASE_URL"
        )

        if not database_url:

            raise RuntimeError(
                "DATABASE_URL is not set."
            )

        _pool = await asyncpg.create_pool(
            database_url,
            min_size=1,
            max_size=5,
            command_timeout=30,
        )

        logger.info(
            "Postgres pool created."
        )

    return _pool


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

async def init_db():

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS signals_log (

                id SERIAL PRIMARY KEY,

                pair TEXT NOT NULL,

                direction TEXT NOT NULL,

                confidence INTEGER NOT NULL,

                confluence INTEGER NOT NULL,

                entry DOUBLE PRECISION NOT NULL,

                sl DOUBLE PRECISION NOT NULL,

                tp1 DOUBLE PRECISION NOT NULL,

                tp2 DOUBLE PRECISION NOT NULL,

                tp3 DOUBLE PRECISION NOT NULL,

                asset_type TEXT NOT NULL,

                created_at TIMESTAMPTZ
                    NOT NULL DEFAULT now()
            )
            """
        )

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS signal_outcomes (

                id SERIAL PRIMARY KEY,

                signal_id INTEGER
                    REFERENCES signals_log(id)
                    ON DELETE CASCADE,

                pair TEXT NOT NULL,

                direction TEXT NOT NULL,

                entry DOUBLE PRECISION NOT NULL,

                sl DOUBLE PRECISION NOT NULL,

                tp1 DOUBLE PRECISION NOT NULL,

                tp2 DOUBLE PRECISION NOT NULL,

                tp3 DOUBLE PRECISION NOT NULL,

                status TEXT NOT NULL
                    DEFAULT 'ACTIVE',

                tp1_hit BOOLEAN NOT NULL
                    DEFAULT FALSE,

                tp2_hit BOOLEAN NOT NULL
                    DEFAULT FALSE,

                tp3_hit BOOLEAN NOT NULL
                    DEFAULT FALSE,

                outcome TEXT,

                entry_price DOUBLE PRECISION,

                exit_price DOUBLE PRECISION,

                realized_r DOUBLE PRECISION,

                opened_at TIMESTAMPTZ
                    NOT NULL DEFAULT now(),

                tp1_at TIMESTAMPTZ,

                tp2_at TIMESTAMPTZ,

                tp3_at TIMESTAMPTZ,

                closed_at TIMESTAMPTZ,

                last_price DOUBLE PRECISION,

                last_checked_at TIMESTAMPTZ,

                asset_type TEXT,

                created_at TIMESTAMPTZ
                    NOT NULL DEFAULT now()
            )
            """
        )

        await conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_signal_outcomes_active_signal
            ON signal_outcomes(signal_id)
            WHERE status = 'ACTIVE'
            """
        )

        # --------------------------------------------------------
        # AUTOMATION SETTINGS
        #
        # One row per Telegram chat_id. automation_enabled controls
        # whether THAT user's signals enter the automated-execution
        # path. See execution/decision_engine.py for the important
        # caveat that only the account owner's flag can ever result
        # in a real mt5.order_send() call, because only one broker
        # account is connected.
        # --------------------------------------------------------

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS automation_settings (

                chat_id BIGINT PRIMARY KEY,

                automation_enabled BOOLEAN
                    NOT NULL DEFAULT FALSE,

                updated_at TIMESTAMPTZ
                    NOT NULL DEFAULT now()
            )
            """
        )

        # --------------------------------------------------------
        # AUTOMATED DECISIONS
        #
        # Tracks how many automated live-execution attempts a
        # chat_id has used up on a given calendar date, so the
        # $10-$50 -> 5/day and >$50 -> 10/day tiers can be enforced
        # across scheduler restarts and Railway redeploys.
        # --------------------------------------------------------

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS automated_decisions (

                chat_id BIGINT NOT NULL,

                decision_date DATE
                    NOT NULL DEFAULT CURRENT_DATE,

                count INTEGER
                    NOT NULL DEFAULT 0,

                PRIMARY KEY (
                    chat_id,
                    decision_date
                )
            )
            """
        )

        # --------------------------------------------------------
        # AUTOMATED EXECUTIONS
        #
        # Audit trail of every live order attempt, independent of
        # Telegram message history. Written regardless of success
        # or failure.
        # --------------------------------------------------------

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS automated_executions (

                id SERIAL PRIMARY KEY,

                chat_id BIGINT NOT NULL,

                pair TEXT NOT NULL,

                direction TEXT NOT NULL,

                success BOOLEAN NOT NULL,

                reason TEXT,

                ticket BIGINT,

                retcode INTEGER,

                created_at TIMESTAMPTZ
                    NOT NULL DEFAULT now()
            )
            """
        )

    logger.info(
        "Database tables ready."
    )


# ============================================================
# SAVE SIGNAL
# ============================================================

async def save_signal(sig):

    try:

        pool = await get_pool()

        async with pool.acquire() as conn:

            signal_id = await conn.fetchval(
                """
                INSERT INTO signals_log (

                    pair,
                    direction,
                    confidence,
                    confluence,
                    entry,
                    sl,
                    tp1,
                    tp2,
                    tp3,
                    asset_type

                )
                VALUES (

                    $1,
                    $2,
                    $3,
                    $4,
                    $5,
                    $6,
                    $7,
                    $8,
                    $9,
                    $10

                )
                RETURNING id
                """,

                str(
                    sig.pair
                ),

                str(
                    sig.direction
                ),

                int(
                    getattr(
                        sig,
                        "confidence",
                        0,
                    )
                ),

                int(
                    getattr(
                        sig,
                        "confluence",
                        0,
                    )
                ),

                float(
                    sig.entry
                ),

                float(
                    sig.sl
                ),

                float(
                    sig.tp1
                ),

                float(
                    sig.tp2
                ),

                float(
                    sig.tp3
                ),

                getattr(
                    sig,
                    "asset_type",
                    "forex",
                ),
            )

            logger.info(
                "Signal saved: %s %s | id=%s",
                sig.pair,
                sig.direction,
                signal_id,
            )

            return signal_id

    except Exception as exc:

        logger.exception(
            "save_signal failed for %s: %s",
            getattr(
                sig,
                "pair",
                "?",
            ),
            exc,
        )

        return None


# ============================================================
# CREATE OUTCOME TRACKING
# ============================================================

async def create_outcome_tracking(
    signal_id: int,
    sig,
):

    pool = await get_pool()

    async with pool.acquire() as conn:

        row = await conn.fetchrow(
            """
            INSERT INTO signal_outcomes (

                signal_id,
                pair,
                direction,
                entry,
                sl,
                tp1,
                tp2,
                tp3,
                entry_price,
                asset_type

            )
            VALUES (

                $1,
                $2,
                $3,
                $4,
                $5,
                $6,
                $7,
                $8,
                $9,
                $10

            )

            ON CONFLICT DO NOTHING

            RETURNING *
            """,

            signal_id,

            str(
                sig.pair
            ),

            str(
                sig.direction
            ),

            float(
                sig.entry
            ),

            float(
                sig.sl
            ),

            float(
                sig.tp1
            ),

            float(
                sig.tp2
            ),

            float(
                sig.tp3
            ),

            float(
                sig.entry
            ),

            getattr(
                sig,
                "asset_type",
                "forex",
            ),
        )

        if row is not None:

            logger.info(
                "Outcome tracking created: "
                "signal_id=%s pair=%s",
                signal_id,
                sig.pair,
            )

            return dict(row)

        existing = await conn.fetchrow(
            """
            SELECT *
            FROM signal_outcomes
            WHERE signal_id = $1
              AND status = 'ACTIVE'
            LIMIT 1
            """,
            signal_id,
        )

        return (
            dict(existing)
            if existing
            else None
        )


# ============================================================
# ACTIVE OUTCOMES
# ============================================================

async def get_active_outcomes():

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT *
            FROM signal_outcomes
            WHERE status = 'ACTIVE'
            ORDER BY opened_at ASC
            """
        )

    return [
        dict(row)
        for row in rows
    ]


# ============================================================
# UPDATE OUTCOME
# ============================================================

async def update_outcome(
    outcome_id: int,
    *,
    status: str | None = None,
    outcome: str | None = None,
    last_price: float | None = None,
    exit_price: float | None = None,
    realized_r: float | None = None,
    tp1_hit: bool | None = None,
    tp2_hit: bool | None = None,
    tp3_hit: bool | None = None,
    tp1_at=None,
    tp2_at=None,
    tp3_at=None,
    closed_at=None,
):

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            UPDATE signal_outcomes
            SET

                status =
                    COALESCE($2, status),

                outcome =
                    COALESCE($3, outcome),

                last_price =
                    COALESCE($4, last_price),

                exit_price =
                    COALESCE($5, exit_price),

                realized_r =
                    COALESCE($6, realized_r),

                tp1_hit =
                    COALESCE($7, tp1_hit),

                tp2_hit =
                    COALESCE($8, tp2_hit),

                tp3_hit =
                    COALESCE($9, tp3_hit),

                tp1_at =
                    COALESCE($10, tp1_at),

                tp2_at =
                    COALESCE($11, tp2_at),

                tp3_at =
                    COALESCE($12, tp3_at),

                closed_at =
                    COALESCE($13, closed_at),

                last_checked_at = now()

            WHERE id = $1
            """,

            outcome_id,
            status,
            outcome,
            last_price,
            exit_price,
            realized_r,
            tp1_hit,
            tp2_hit,
            tp3_hit,
            tp1_at,
            tp2_at,
            tp3_at,
            closed_at,
        )


# ============================================================
# OUTCOME STATS
# ============================================================

async def get_outcome_stats():

    pool = await get_pool()

    async with pool.acquire() as conn:

        total = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            """
        )

        active = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            WHERE status = 'ACTIVE'
            """
        )

        wins = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            WHERE outcome = 'WIN'
            """
        )

        losses = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            WHERE outcome = 'LOSS'
            """
        )

        tp1_hits = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            WHERE tp1_hit = TRUE
            """
        )

        tp2_hits = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            WHERE tp2_hit = TRUE
            """
        )

        tp3_hits = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signal_outcomes
            WHERE tp3_hit = TRUE
            """
        )

        avg_r = await conn.fetchval(
            """
            SELECT AVG(realized_r)
            FROM signal_outcomes
            WHERE realized_r IS NOT NULL
            """
        )

    closed = (
        (wins or 0)
        + (losses or 0)
    )

    win_rate = (
        round(
            (wins / closed) * 100,
            1,
        )
        if closed
        else 0
    )

    return {
        "total": total or 0,
        "active": active or 0,
        "wins": wins or 0,
        "losses": losses or 0,
        "win_rate": win_rate,
        "tp1_hits": tp1_hits or 0,
        "tp2_hits": tp2_hits or 0,
        "tp3_hits": tp3_hits or 0,
        "average_r": (
            round(
                float(avg_r),
                3,
            )
            if avg_r is not None
            else 0
        ),
    }


# ============================================================
# GENERAL STATS
# ============================================================

async def get_stats():

    pool = await get_pool()

    async with pool.acquire() as conn:

        total = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            """
        )

        last_24h = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            WHERE created_at >
                now() - interval '24 hours'
            """
        )

        avg_conf = await conn.fetchval(
            """
            SELECT AVG(confidence)
            FROM signals_log
            """
        )

        by_dir_rows = await conn.fetch(
            """
            SELECT
                direction,
                COUNT(*) AS c
            FROM signals_log
            GROUP BY direction
            ORDER BY direction
            """
        )

        by_asset_rows = await conn.fetch(
            """
            SELECT
                asset_type,
                COUNT(*) AS c
            FROM signals_log
            GROUP BY asset_type
            ORDER BY asset_type
            """
        )

    return {
        "total_signals": total or 0,

        "last_24h": last_24h or 0,

        "avg_confidence": (
            round(
                float(avg_conf),
                1,
            )
            if avg_conf is not None
            else 0
        ),

        "by_direction": {
            row["direction"]: row["c"]
            for row in by_dir_rows
        },

        "by_asset_type": {
            row["asset_type"]: row["c"]
            for row in by_asset_rows
        },
    }


# ============================================================
# HISTORY
# ============================================================

async def get_history(
    limit: int = 50,
):

    limit = max(
        1,
        min(
            int(limit),
            200,
        ),
    )

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT

                id,
                pair,
                direction,
                confidence,
                confluence,
                entry,
                sl,
                tp1,
                tp2,
                tp3,
                asset_type,
                created_at

            FROM signals_log

            ORDER BY created_at DESC

            LIMIT $1
            """,
            limit,
        )

    return [
        dict(row)
        for row in rows
    ]


# ============================================================
# AUTOMATION SETTINGS
# ============================================================

async def get_automation_enabled(
    chat_id: int,
) -> bool:
    """
    Return whether automation is enabled for a given chat_id.

    Defaults to False for any chat_id with no saved row, so
    automation is opt-in, never opt-out.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        value = await conn.fetchval(
            """
            SELECT automation_enabled
            FROM automation_settings
            WHERE chat_id = $1
            """,
            int(chat_id),
        )

    return bool(value) if value is not None else False


async def set_automation_enabled(
    chat_id: int,
    enabled: bool,
) -> None:
    """
    Enable or disable automation for a given chat_id.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            INSERT INTO automation_settings (
                chat_id,
                automation_enabled,
                updated_at
            )
            VALUES ($1, $2, now())
            ON CONFLICT (chat_id)
            DO UPDATE SET
                automation_enabled = EXCLUDED.automation_enabled,
                updated_at = now()
            """,
            int(chat_id),
            bool(enabled),
        )

    logger.info(
        "Automation %s for chat_id=%s",
        "ENABLED" if enabled else "DISABLED",
        chat_id,
    )


# ============================================================
# AUTOMATED DECISION COUNTER
# ============================================================

async def get_automated_decision_count_today(
    chat_id: int,
) -> int:
    """
    Return how many automated live-execution decisions this
    chat_id has used up today (server date, UTC-based CURRENT_DATE).
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        value = await conn.fetchval(
            """
            SELECT count
            FROM automated_decisions
            WHERE chat_id = $1
              AND decision_date = CURRENT_DATE
            """,
            int(chat_id),
        )

    return int(value) if value is not None else 0


async def increment_automated_decision_count(
    chat_id: int,
) -> int:
    """
    Increment today's automated-decision counter for chat_id and
    return the new count.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        new_count = await conn.fetchval(
            """
            INSERT INTO automated_decisions (
                chat_id,
                decision_date,
                count
            )
            VALUES ($1, CURRENT_DATE, 1)
            ON CONFLICT (chat_id, decision_date)
            DO UPDATE SET
                count = automated_decisions.count + 1
            RETURNING count
            """,
            int(chat_id),
        )

    return int(new_count)


# ============================================================
# AUTOMATED EXECUTION AUDIT LOG
# ============================================================

async def save_automated_execution(
    chat_id: int,
    pair: str,
    direction: str,
    success: bool,
    reason: str,
    ticket: int | None = None,
    retcode: int | None = None,
) -> None:
    """
    Record one live-execution attempt, successful or not.

    This is independent of Telegram message history so the trade
    history survives even if a message fails to send or is deleted.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            INSERT INTO automated_executions (
                chat_id,
                pair,
                direction,
                success,
                reason,
                ticket,
                retcode
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            int(chat_id),
            str(pair),
            str(direction),
            bool(success),
            str(reason) if reason is not None else None,
            int(ticket) if ticket else None,
            int(retcode) if retcode is not None else None,
        )

    logger.info(
        "Automated execution logged: chat_id=%s pair=%s success=%s",
        chat_id,
        pair,
        success,
    )


async def get_recent_automated_executions(
    limit: int = 50,
) -> list[dict]:
    """
    Return the most recent live-execution attempts (successful or
    not), newest first. Used by the web dashboard's trade log.
    """

    limit = max(1, min(int(limit), 200))

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT
                id,
                chat_id,
                pair,
                direction,
                success,
                reason,
                ticket,
                retcode,
                created_at
            FROM automated_executions
            ORDER BY created_at DESC
            LIMIT $1
            """,
            limit,
        )

    return [dict(row) for row in rows]