import asyncio
import logging
from datetime import datetime, timezone

from db import get_pool, build_signal_id

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger("migrate_signals")

# Signals older than this are no longer considered live.
MAX_SIGNAL_AGE_HOURS = 72


async def migrate() -> None:
    pool = await get_pool()

    async with pool.acquire() as conn:

        # ====================================================
        # 1. BACKFILL MISSING SIGNAL IDs
        # ====================================================

        rows = await conn.fetch(
            """
            SELECT
                id,
                pair,
                direction,
                entry,
                sl,
                tp1,
                tp2,
                tp3
            FROM signals_log
            WHERE signal_id IS NULL
            ORDER BY id ASC
            """
        )

        logger.info(
            "Found %s records without signal_id",
            len(rows),
        )

        for row in rows:

            row_id = row["id"]

            # ------------------------------------------------
            # Incomplete legacy record
            # ------------------------------------------------

            required = [
                row["pair"],
                row["direction"],
                row["entry"],
                row["sl"],
                row["tp1"],
                row["tp2"],
                row["tp3"],
            ]

            incomplete = any(
                value is None
                for value in required
            )

            if incomplete:

                legacy_id = (
                    f"legacy-invalid-{row_id}"
                )

                await conn.execute(
                    """
                    UPDATE signals_log
                    SET
                        signal_id = $1,
                        status = 'CLOSED',
                        outcome = 'INVALID',
                        closed_at = COALESCE(
                            closed_at,
                            now()
                        ),
                        last_checked_at = now()
                    WHERE id = $2
                    """,
                    legacy_id,
                    row_id,
                )

                logger.warning(
                    "Marked incomplete legacy signal %s as INVALID",
                    row_id,
                )

                continue

            # ------------------------------------------------
            # Complete legacy record
            #
            # We deliberately give legacy records a unique
            # ID rather than pretending they are the same
            # setup as a new signal.
            # ------------------------------------------------

            base_id = (
                f"{str(row['pair']).upper()}|"
                f"{str(row['direction']).upper()}|"
                f"{float(row['entry']):.8f}|"
                f"{float(row['sl']):.8f}|"
                f"{float(row['tp1']):.8f}|"
                f"{float(row['tp2']):.8f}|"
                f"{float(row['tp3']):.8f}"
            )

            signal_id = (
                f"legacy-{row_id}-{base_id}"
            )

            await conn.execute(
                """
                UPDATE signals_log
                SET signal_id = $1
                WHERE id = $2
                """,
                signal_id,
                row_id,
            )

            logger.info(
                "Backfilled signal_id for legacy row %s",
                row_id,
            )

        # ====================================================
        # 2. CLOSE STALE OPEN SIGNALS
        # ====================================================

        stale_rows = await conn.fetch(
            """
            SELECT
                id,
                pair,
                created_at
            FROM signals_log
            WHERE status = 'OPEN'
              AND created_at <
                  now() - ($1 * interval '1 hour')
            ORDER BY created_at ASC
            """,
            MAX_SIGNAL_AGE_HOURS,
        )

        logger.info(
            "Found %s stale OPEN signals",
            len(stale_rows),
        )

        for row in stale_rows:

            await conn.execute(
                """
                UPDATE signals_log
                SET
                    status = 'CLOSED',
                    outcome = 'STALE',
                    closed_at = COALESCE(
                        closed_at,
                        now()
                    ),
                    last_checked_at = now()
                WHERE id = $1
                  AND status = 'OPEN'
                """,
                row["id"],
            )

            logger.info(
                "Closed stale signal id=%s pair=%s created=%s",
                row["id"],
                row["pair"],
                row["created_at"],
            )

        # ====================================================
        # 3. CLOSE REMAINING INCOMPLETE OPEN RECORDS
        # ====================================================

        invalid_rows = await conn.fetch(
            """
            SELECT
                id,
                pair
            FROM signals_log
            WHERE status = 'OPEN'
              AND (
                    sl IS NULL
                 OR tp1 IS NULL
                 OR tp2 IS NULL
                 OR tp3 IS NULL
                 OR entry IS NULL
              )
            """
        )

        logger.info(
            "Found %s incomplete OPEN signals",
            len(invalid_rows),
        )

        for row in invalid_rows:

            await conn.execute(
                """
                UPDATE signals_log
                SET
                    status = 'CLOSED',
                    outcome = 'INVALID',
                    closed_at = COALESCE(
                        closed_at,
                        now()
                    ),
                    last_checked_at = now()
                WHERE id = $1
                  AND status = 'OPEN'
                """,
                row["id"],
            )

            logger.warning(
                "Closed incomplete OPEN signal id=%s pair=%s",
                row["id"],
                row["pair"],
            )

        # ====================================================
        # 4. FINAL VERIFICATION
        # ====================================================

        total = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            """
        )

        open_count = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            WHERE status = 'OPEN'
            """
        )

        stale_count = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            WHERE outcome = 'STALE'
            """
        )

        invalid_count = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            WHERE outcome = 'INVALID'
            """
        )

        missing_id_count = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM signals_log
            WHERE signal_id IS NULL
            """
        )

    logger.info(
        "============================================"
    )

    logger.info(
        "SIGNAL DATABASE MIGRATION COMPLETE"
    )

    logger.info(
        "Total records: %s",
        total,
    )

    logger.info(
        "OPEN records: %s",
        open_count,
    )

    logger.info(
        "STALE records: %s",
        stale_count,
    )

    logger.info(
        "INVALID records: %s",
        invalid_count,
    )

    logger.info(
        "Missing signal_id: %s",
        missing_id_count,
    )

    logger.info(
        "============================================"
    )

    if missing_id_count != 0:
        raise RuntimeError(
            "Migration incomplete: some records "
            "still have NULL signal_id."
        )

    if open_count < 0:
        raise RuntimeError(
            "Unexpected negative OPEN count."
        )


if __name__ == "__main__":
    asyncio.run(migrate())