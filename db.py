"""
TrendGuard AI — PostgreSQL Database

Stores:

    signals_log
    signal_outcomes

IMPORTANT:
    Database only.
    No trading execution.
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