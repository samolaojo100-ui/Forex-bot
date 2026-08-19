# db.py

import logging
import os
from typing import Optional

import asyncpg
from dotenv import load_dotenv

# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "",
).strip()

_pool: Optional[asyncpg.Pool] = None


# ============================================================
# DATABASE POOL
# ============================================================

async def get_pool() -> asyncpg.Pool:
    """
    Return the shared PostgreSQL connection pool.

    Loads DATABASE_URL directly so this module also works
    when imported from standalone commands.
    """

    global _pool

    if _pool is None:

        database_url = (
            os.getenv(
                "DATABASE_URL",
                "",
            ).strip()
            or DATABASE_URL
        )

        if not database_url:
            raise RuntimeError(
                "DATABASE_URL not set. "
                "Check your .env file or environment variables."
            )

        _pool = await asyncpg.create_pool(
            database_url,
            min_size=1,
            max_size=5,
        )

        logger.info(
            "✅ Postgres pool created"
        )

    return _pool


# ============================================================
# CLOSE POOL
# ============================================================

async def close_pool() -> None:
    global _pool

    if _pool is not None:
        await _pool.close()
        _pool = None

        logger.info(
            "✅ Postgres pool closed"
        )


# ============================================================
# EXACT SIGNAL ID
# ============================================================

def build_signal_id(sig) -> str:
    """
    Exact signal configuration ID.

    Kept for compatibility and exact historical identity.
    """

    pair = str(
        getattr(
            sig,
            "pair",
            "",
        )
    ).upper()

    direction = str(
        getattr(
            sig,
            "direction",
            "",
        )
    ).upper()

    entry = float(
        getattr(
            sig,
            "entry",
            0.0,
        )
    )

    sl = float(
        getattr(
            sig,
            "sl",
            0.0,
        )
    )

    tp1 = float(
        getattr(
            sig,
            "tp1",
            0.0,
        )
    )

    tp2 = float(
        getattr(
            sig,
            "tp2",
            0.0,
        )
    )

    tp3 = float(
        getattr(
            sig,
            "tp3",
            0.0,
        )
    )

    return (
        f"{pair}|"
        f"{direction}|"
        f"{entry:.8f}|"
        f"{sl:.8f}|"
        f"{tp1:.8f}|"
        f"{tp2:.8f}|"
        f"{tp3:.8f}"
    )


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

async def init_db() -> None:
    """
    Create signals_log and safely migrate older versions.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS signals_log (
                id SERIAL PRIMARY KEY,

                signal_id TEXT,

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

                status TEXT NOT NULL DEFAULT 'OPEN',
                outcome TEXT,

                exit_price DOUBLE PRECISION,

                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

                tp1_hit_at TIMESTAMPTZ,
                tp2_hit_at TIMESTAMPTZ,
                tp3_hit_at TIMESTAMPTZ,
                sl_hit_at TIMESTAMPTZ,

                closed_at TIMESTAMPTZ,
                last_checked_at TIMESTAMPTZ,

                touch_count INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        migrations = {
            "signal_id": "TEXT",
            "status": "TEXT NOT NULL DEFAULT 'OPEN'",
            "outcome": "TEXT",
            "exit_price": "DOUBLE PRECISION",
            "tp1_hit_at": "TIMESTAMPTZ",
            "tp2_hit_at": "TIMESTAMPTZ",
            "tp3_hit_at": "TIMESTAMPTZ",
            "sl_hit_at": "TIMESTAMPTZ",
            "closed_at": "TIMESTAMPTZ",
            "last_checked_at": "TIMESTAMPTZ",
            "touch_count": "INTEGER NOT NULL DEFAULT 0",
        }

        for column_name, definition in migrations.items():

            await conn.execute(
                f"""
                ALTER TABLE signals_log
                ADD COLUMN IF NOT EXISTS
                {column_name} {definition}
                """
            )

        await conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            signals_log_signal_id_uq
            ON signals_log(signal_id)
            WHERE signal_id IS NOT NULL
            """
        )

        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS
            signals_log_open_pair_idx
            ON signals_log(pair)
            WHERE status = 'OPEN'
            """
        )

        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS
            signals_log_created_at_idx
            ON signals_log(created_at DESC)
            """
        )

    logger.info(
        "✅ signals_log table ready"
    )


# ============================================================
# ANY OPEN SIGNAL FOR PAIR
# ============================================================

async def has_open_signal(
    pair: str,
) -> bool:
    """
    Return True if the pair has any OPEN signal.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        row = await conn.fetchrow(
            """
            SELECT 1
            FROM signals_log
            WHERE pair = $1
              AND status = 'OPEN'
            LIMIT 1
            """,
            str(pair),
        )

    return row is not None


# ============================================================
# SETUP-LEVEL DUPLICATE CHECK
# ============================================================

async def has_open_setup(
    pair: str,
    direction: str,
    entry: float,
    tolerance_fraction: float = 0.25,
) -> bool:
    """
    Check whether a materially similar setup is already OPEN.

    Same setup means:
        - same pair
        - same direction
        - new entry is close to the existing entry

    Entry tolerance is based on the existing signal's
    entry-to-stop distance.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT
                entry,
                sl
            FROM signals_log
            WHERE pair = $1
              AND direction = $2
              AND status = 'OPEN'
            """,
            str(pair),
            str(direction).upper(),
        )

    new_entry = float(entry)

    for row in rows:

        try:
            old_entry = float(
                row["entry"]
            )

            old_sl = float(
                row["sl"]
            )

        except (
            TypeError,
            ValueError,
        ):
            continue

        risk_distance = abs(
            old_entry - old_sl
        )

        if risk_distance <= 0:
            continue

        allowed_distance = (
            risk_distance
            * float(tolerance_fraction)
        )

        if abs(
            new_entry - old_entry
        ) <= allowed_distance:

            return True

    return False


# ============================================================
# SAVE ONE MARKET SIGNAL
# ============================================================

async def save_signal(
    sig,
    signal_id: Optional[str] = None,
) -> bool:
    """
    Persist one market signal globally.

    This record is NOT tied to a Telegram recipient.

    Returns:
        True  = newly inserted
        False = already exists or failed
    """

    try:

        pool = await get_pool()

        stable_id = (
            signal_id
            or build_signal_id(sig)
        )

        async with pool.acquire() as conn:

            row = await conn.fetchrow(
                """
                INSERT INTO signals_log (
                    signal_id,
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
                    status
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
                    $10,
                    $11,
                    'OPEN'
                )
                ON CONFLICT (signal_id)
                DO NOTHING
                RETURNING id
                """,
                stable_id,
                str(sig.pair),
                str(sig.direction),
                int(sig.confidence),
                int(sig.confluence),
                float(sig.entry),
                float(sig.sl),
                float(sig.tp1),
                float(sig.tp2),
                float(sig.tp3),
                str(sig.asset_type),
            )

        if row is None:

            logger.info(
                "Signal already persisted: %s",
                stable_id,
            )

            return False

        logger.info(
            "✅ New market signal persisted: %s",
            stable_id,
        )

        return True

    except Exception as exc:

        logger.error(
            "Failed to save signal %s: %s",
            getattr(
                sig,
                "pair",
                "?",
            ),
            exc,
            exc_info=True,
        )

        return False


# ============================================================
# OPEN SIGNALS
# ============================================================

async def get_open_signals():
    """
    Return all OPEN signals.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT *
            FROM signals_log
            WHERE status = 'OPEN'
            ORDER BY created_at ASC
            """
        )

    return [
        dict(row)
        for row in rows
    ]


# ============================================================
# INTERNAL STAGE MARKER
# ============================================================

async def _mark_stage(
    signal_id: str,
    stage: str,
    price: float,
) -> bool:
    """
    Mark TP1 / TP2 / TP3 / SL.

    TP1 and TP2 keep the signal OPEN.
    TP3 and SL close the signal.
    """

    pool = await get_pool()

    async with pool.acquire() as conn:

        if stage == "tp1":

            row = await conn.fetchrow(
                """
                UPDATE signals_log
                SET
                    tp1_hit_at = COALESCE(
                        tp1_hit_at,
                        now()
                    ),
                    last_checked_at = now(),
                    touch_count =
                        touch_count + 1
                WHERE signal_id = $1
                  AND status = 'OPEN'
                RETURNING id
                """,
                str(signal_id),
            )

        elif stage == "tp2":

            row = await conn.fetchrow(
                """
                UPDATE signals_log
                SET
                    tp2_hit_at = COALESCE(
                        tp2_hit_at,
                        now()
                    ),
                    last_checked_at = now(),
                    touch_count =
                        touch_count + 1
                WHERE signal_id = $1
                  AND status = 'OPEN'
                RETURNING id
                """,
                str(signal_id),
            )

        elif stage == "tp3":

            row = await conn.fetchrow(
                """
                UPDATE signals_log
                SET
                    tp3_hit_at = COALESCE(
                        tp3_hit_at,
                        now()
                    ),
                    status = 'CLOSED',
                    outcome = 'TP3',
                    exit_price = $2,
                    closed_at = now(),
                    last_checked_at = now(),
                    touch_count =
                        touch_count + 1
                WHERE signal_id = $1
                  AND status = 'OPEN'
                RETURNING id
                """,
                str(signal_id),
                float(price),
            )

        elif stage == "sl":

            row = await conn.fetchrow(
                """
                UPDATE signals_log
                SET
                    sl_hit_at = COALESCE(
                        sl_hit_at,
                        now()
                    ),
                    status = 'CLOSED',
                    outcome = 'SL',
                    exit_price = $2,
                    closed_at = now(),
                    last_checked_at = now(),
                    touch_count =
                        touch_count + 1
                WHERE signal_id = $1
                  AND status = 'OPEN'
                RETURNING id
                """,
                str(signal_id),
                float(price),
            )

        else:

            return False

    return row is not None


# ============================================================
# OUTCOME WRAPPERS
# ============================================================

async def mark_tp1(
    signal_id: str,
    price: float,
) -> bool:
    return await _mark_stage(
        signal_id,
        "tp1",
        price,
    )


async def mark_tp2(
    signal_id: str,
    price: float,
) -> bool:
    return await _mark_stage(
        signal_id,
        "tp2",
        price,
    )


async def mark_tp3(
    signal_id: str,
    price: float,
) -> bool:
    return await _mark_stage(
        signal_id,
        "tp3",
        price,
    )


async def mark_sl(
    signal_id: str,
    price: float,
) -> bool:
    return await _mark_stage(
        signal_id,
        "sl",
        price,
    )


# ============================================================
# SIGNAL HEARTBEAT
# ============================================================

async def touch_signal(
    signal_id: str,
) -> bool:

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            UPDATE signals_log
            SET
                last_checked_at = now(),
                touch_count =
                    touch_count + 1
            WHERE signal_id = $1
              AND status = 'OPEN'
            """,
            str(signal_id),
        )

    return True


# ============================================================
# STATISTICS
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

        by_direction = await conn.fetch(
            """
            SELECT
                direction,
                COUNT(*) AS c
            FROM signals_log
            GROUP BY direction
            """
        )

        by_asset = await conn.fetch(
            """
            SELECT
                asset_type,
                COUNT(*) AS c
            FROM signals_log
            GROUP BY asset_type
            """
        )

        outcomes = await conn.fetch(
            """
            SELECT
                COALESCE(
                    outcome,
                    'OPEN'
                ) AS outcome,
                COUNT(*) AS c
            FROM signals_log
            GROUP BY COALESCE(
                outcome,
                'OPEN'
            )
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
            if avg_conf
            else 0.0
        ),
        "by_direction": {
            row["direction"]: row["c"]
            for row in by_direction
        },
        "by_asset_type": {
            row["asset_type"]: row["c"]
            for row in by_asset
        },
        "by_outcome": {
            row["outcome"]: row["c"]
            for row in outcomes
        },
    }


# ============================================================
# HISTORY
# ============================================================

async def get_history(
    limit: int = 50,
):

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT *
            FROM signals_log
            ORDER BY created_at DESC
            LIMIT $1
            """,
            int(limit),
        )

    return [
        dict(row)
        for row in rows
    ]