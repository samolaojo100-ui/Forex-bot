import os
import logging

from dotenv import load_dotenv
import asyncpg


# ---------------------------------------------------------------------------
# ENVIRONMENT
# ---------------------------------------------------------------------------

# Explicitly load the .env file before reading DATABASE_URL.
load_dotenv()


logger = logging.getLogger(__name__)

_pool = None


# ---------------------------------------------------------------------------
# CONNECTION POOL
# ---------------------------------------------------------------------------

async def get_pool():
    global _pool

    if _pool is None:
        database_url = os.getenv("DATABASE_URL")

        if not database_url:
            raise RuntimeError(
                "DATABASE_URL is not set â€” check your .env file "
                "or Railway environment variables"
            )

        _pool = await asyncpg.create_pool(
            database_url,
            min_size=1,
            max_size=5,
        )

        logger.info("Postgres pool created")

    return _pool


# ---------------------------------------------------------------------------
# DATABASE INITIALIZATION
# ---------------------------------------------------------------------------

async def init_db():
    """
    Create the signals_log table if it does not already exist.

    Safe to call every time the API starts.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS signals_log (
                id           SERIAL PRIMARY KEY,
                pair         TEXT NOT NULL,
                direction    TEXT NOT NULL,
                confidence   INTEGER NOT NULL,
                confluence   INTEGER NOT NULL,
                entry        DOUBLE PRECISION NOT NULL,
                sl           DOUBLE PRECISION NOT NULL,
                tp1          DOUBLE PRECISION NOT NULL,
                tp2          DOUBLE PRECISION NOT NULL,
                tp3          DOUBLE PRECISION NOT NULL,
                asset_type   TEXT NOT NULL,
                created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )

    logger.info("signals_log table ready")


# ---------------------------------------------------------------------------
# SAVE SIGNAL
# ---------------------------------------------------------------------------

async def save_signal(sig):
    """
    Save a qualifying signal.

    Database failures are logged rather than being allowed to
    break the Telegram/bot pipeline.
    """

    try:
        pool = await get_pool()

        async with pool.acquire() as conn:
            await conn.execute(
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
                """,
                sig.pair,
                sig.direction,
                sig.confidence,
                sig.confluence,
                sig.entry,
                sig.sl,
                sig.tp1,
                sig.tp2,
                sig.tp3,
                sig.asset_type,
            )

    except Exception as e:
        logger.warning(
            "save_signal failed for %s: %s",
            getattr(sig, "pair", "?"),
            e,
        )


# ---------------------------------------------------------------------------
# STATS
# ---------------------------------------------------------------------------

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
            WHERE created_at > now() - interval '24 hours'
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
            round(float(avg_conf), 1)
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


# ---------------------------------------------------------------------------
# SIGNAL HISTORY
# ---------------------------------------------------------------------------

async def get_history(limit: int = 50):
    limit = max(1, min(int(limit), 200))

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

    return [dict(row) for row in rows]
