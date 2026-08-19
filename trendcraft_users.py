"""
TrendCraft — User Data Layer

Owns:
    - user accounts
    - per-user settings
    - per-user Telegram identity
    - per-user watchlist
    - per-user signal history ownership
    - broker connection metadata

Uses the EXISTING PostgreSQL pool from db.py.

IMPORTANT:
    - No plaintext broker passwords.
    - No Telegram bot tokens in PostgreSQL.
    - Automatic trading remains disabled.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from typing import Any

import asyncpg

from db import get_pool


# ============================================================
# DATABASE SCHEMA
# ============================================================

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS pgcrypto;


-- ==========================================================
-- USERS
-- ==========================================================

CREATE TABLE IF NOT EXISTS trendcraft_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    email TEXT NOT NULL UNIQUE,

    password_hash TEXT NOT NULL,

    display_name TEXT NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================================
-- USER SETTINGS
-- ==========================================================

CREATE TABLE IF NOT EXISTS trendcraft_user_settings (
    user_id UUID PRIMARY KEY
        REFERENCES trendcraft_users(id)
        ON DELETE CASCADE,

    trading_mode TEXT NOT NULL DEFAULT 'MANUAL'
        CHECK (
            trading_mode IN (
                'MANUAL',
                'AUTOMATIC'
            )
        ),

    risk_percent NUMERIC(6,3) NOT NULL DEFAULT 1.000
        CHECK (
            risk_percent > 0
            AND risk_percent <= 5
        ),

    preferred_currency TEXT NOT NULL DEFAULT 'USD'
        CHECK (
            char_length(preferred_currency) = 3
        ),

    telegram_enabled BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================================
-- USER TELEGRAM IDENTITY
-- ==========================================================

CREATE TABLE IF NOT EXISTS trendcraft_user_telegram (
    user_id UUID PRIMARY KEY
        REFERENCES trendcraft_users(id)
        ON DELETE CASCADE,

    telegram_chat_id BIGINT NOT NULL UNIQUE,

    telegram_username TEXT,

    telegram_display_name TEXT,

    verified BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================================
-- USER WATCHLIST
-- ==========================================================

CREATE TABLE IF NOT EXISTS trendcraft_user_watchlist (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES trendcraft_users(id)
        ON DELETE CASCADE,

    symbol TEXT NOT NULL,

    timeframe TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (
        user_id,
        symbol,
        timeframe
    )
);


-- ==========================================================
-- USER SIGNAL HISTORY
-- ==========================================================

CREATE TABLE IF NOT EXISTS trendcraft_user_signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES trendcraft_users(id)
        ON DELETE CASCADE,

    source_signal_id TEXT,

    symbol TEXT NOT NULL,

    direction TEXT,

    status TEXT,

    confidence NUMERIC(6,3),

    entry NUMERIC,

    stop_loss NUMERIC,

    take_profit_1 NUMERIC,

    take_profit_2 NUMERIC,

    take_profit_3 NUMERIC,

    risk_percent NUMERIC(6,3),

    message_sent BOOLEAN NOT NULL DEFAULT FALSE,

    telegram_message_id BIGINT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ==========================================================
-- BROKER CONNECTION METADATA
-- ==========================================================

CREATE TABLE IF NOT EXISTS trendcraft_broker_connections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES trendcraft_users(id)
        ON DELETE CASCADE,

    broker_name TEXT NOT NULL,

    platform TEXT NOT NULL DEFAULT 'MetaTrader 5',

    server TEXT NOT NULL,

    account_login BIGINT NOT NULL,

    /*
     * This is only a reference to a future encrypted
     * credentials store.
     *
     * Never store the broker password here.
     */
    credential_ref TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (
        user_id,
        broker_name,
        server,
        account_login
    )
);


-- ==========================================================
-- INDEXES
-- ==========================================================

CREATE INDEX IF NOT EXISTS idx_trendcraft_users_email
    ON trendcraft_users(email);

CREATE INDEX IF NOT EXISTS idx_trendcraft_watchlist_user
    ON trendcraft_user_watchlist(user_id);

CREATE INDEX IF NOT EXISTS idx_trendcraft_user_signals_user
    ON trendcraft_user_signals(user_id);

CREATE INDEX IF NOT EXISTS idx_trendcraft_broker_user
    ON trendcraft_broker_connections(user_id);
"""


# ============================================================
# USER MODEL
# ============================================================

@dataclass
class UserRecord:

    id: str
    email: str
    display_name: str
    is_active: bool
    trading_mode: str
    risk_percent: float
    preferred_currency: str
    telegram_enabled: bool


# ============================================================
# PASSWORD HASHING
# ============================================================

def hash_password(
    password: str,
) -> str:

    if len(password) < 10:
        raise ValueError(
            "Password must be at least 10 characters."
        )

    salt = secrets.token_bytes(16)

    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )

    salt_text = base64.urlsafe_b64encode(
        salt
    ).decode("ascii")

    hash_text = base64.urlsafe_b64encode(
        derived
    ).decode("ascii")

    return (
        "scrypt$16384$8$1$"
        f"{salt_text}$"
        f"{hash_text}"
    )


def verify_password(
    password: str,
    encoded: str,
) -> bool:

    try:

        (
            scheme,
            n,
            r,
            p,
            salt_b64,
            hash_b64,
        ) = encoded.split("$", 5)

        if scheme != "scrypt":
            return False

        salt = base64.urlsafe_b64decode(
            salt_b64
        )

        expected = base64.urlsafe_b64decode(
            hash_b64
        )

        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )

        return secrets.compare_digest(
            actual,
            expected,
        )

    except Exception:
        return False


# ============================================================
# SCHEMA INITIALIZATION
# ============================================================

async def init_user_schema() -> None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            SCHEMA_SQL
        )


# ============================================================
# CREATE USER
# ============================================================

async def create_user(
    email: str,
    password: str,
    display_name: str,
) -> str:

    normalized_email = (
        email.strip().lower()
    )

    normalized_name = (
        display_name.strip()
    )

    if (
        not normalized_email
        or "@" not in normalized_email
    ):
        raise ValueError(
            "A valid email address is required."
        )

    if not normalized_name:
        raise ValueError(
            "Display name is required."
        )

    password_hash = hash_password(
        password
    )

    pool = await get_pool()

    async with pool.acquire() as conn:

        try:

            async with conn.transaction():

                row = await conn.fetchrow(
                    """
                    INSERT INTO trendcraft_users(
                        email,
                        password_hash,
                        display_name
                    )
                    VALUES($1, $2, $3)
                    RETURNING id
                    """,
                    normalized_email,
                    password_hash,
                    normalized_name,
                )

                user_id = str(
                    row["id"]
                )

                await conn.execute(
                    """
                    INSERT INTO trendcraft_user_settings(
                        user_id
                    )
                    VALUES($1)
                    ON CONFLICT (user_id)
                    DO NOTHING
                    """,
                    row["id"],
                )

                return user_id

        except asyncpg.UniqueViolationError as exc:

            raise ValueError(
                "An account with that email already exists."
            ) from exc


# ============================================================
# AUTHENTICATE USER
# ============================================================

async def authenticate_user(
    email: str,
    password: str,
) -> UserRecord | None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        row = await conn.fetchrow(
            """
            SELECT
                u.id,
                u.email,
                u.password_hash,
                u.display_name,
                u.is_active,

                s.trading_mode,
                s.risk_percent,
                s.preferred_currency,
                s.telegram_enabled

            FROM trendcraft_users u

            JOIN trendcraft_user_settings s
                ON s.user_id = u.id

            WHERE u.email = $1
            """,
            email.strip().lower(),
        )

        if not row:
            return None

        if not row["is_active"]:
            return None

        if not verify_password(
            password,
            row["password_hash"],
        ):
            return None

        return UserRecord(
            id=str(row["id"]),
            email=row["email"],
            display_name=row["display_name"],
            is_active=row["is_active"],
            trading_mode=row["trading_mode"],
            risk_percent=float(
                row["risk_percent"]
            ),
            preferred_currency=row[
                "preferred_currency"
            ],
            telegram_enabled=row[
                "telegram_enabled"
            ],
        )


# ============================================================
# GET USER
# ============================================================

async def get_user(
    user_id: str,
) -> UserRecord | None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        row = await conn.fetchrow(
            """
            SELECT
                u.id,
                u.email,
                u.display_name,
                u.is_active,

                s.trading_mode,
                s.risk_percent,
                s.preferred_currency,
                s.telegram_enabled

            FROM trendcraft_users u

            JOIN trendcraft_user_settings s
                ON s.user_id = u.id

            WHERE u.id = $1::uuid
            """,
            user_id,
        )

        if not row:
            return None

        return UserRecord(
            id=str(row["id"]),
            email=row["email"],
            display_name=row["display_name"],
            is_active=row["is_active"],
            trading_mode=row["trading_mode"],
            risk_percent=float(
                row["risk_percent"]
            ),
            preferred_currency=row[
                "preferred_currency"
            ],
            telegram_enabled=row[
                "telegram_enabled"
            ],
        )


# ============================================================
# UPDATE USER SETTINGS
# ============================================================

async def update_user_settings(
    user_id: str,
    trading_mode: str | None = None,
    risk_percent: float | None = None,
    preferred_currency: str | None = None,
    telegram_enabled: bool | None = None,
) -> None:

    assignments: list[str] = []

    values: list[Any] = [
        user_id
    ]

    if trading_mode is not None:

        mode = (
            trading_mode.strip().upper()
        )

        if mode not in {
            "MANUAL",
            "AUTOMATIC",
        }:
            raise ValueError(
                "Trading mode must be MANUAL or AUTOMATIC."
            )

        values.append(mode)

        assignments.append(
            f"trading_mode = ${len(values)}"
        )

    if risk_percent is not None:

        risk = float(
            risk_percent
        )

        if not (
            0 < risk <= 5
        ):
            raise ValueError(
                "Risk percent must be greater than 0 and at most 5."
            )

        values.append(risk)

        assignments.append(
            f"risk_percent = ${len(values)}"
        )

    if preferred_currency is not None:

        currency = (
            preferred_currency
            .strip()
            .upper()
        )

        if len(currency) != 3:
            raise ValueError(
                "Currency must be a 3-letter code."
            )

        values.append(currency)

        assignments.append(
            f"preferred_currency = ${len(values)}"
        )

    if telegram_enabled is not None:

        values.append(
            bool(telegram_enabled)
        )

        assignments.append(
            f"telegram_enabled = ${len(values)}"
        )

    if not assignments:
        return

    assignments.append(
        "updated_at = NOW()"
    )

    query = (
        "UPDATE trendcraft_user_settings "
        "SET "
        + ", ".join(assignments)
        + " WHERE user_id = $1::uuid"
    )

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            query,
            *values,
        )


# ============================================================
# TELEGRAM IDENTITY
# ============================================================

async def set_telegram_identity(
    user_id: str,
    telegram_chat_id: int,
    telegram_username: str | None = None,
    telegram_display_name: str | None = None,
    verified: bool = True,
) -> None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        try:

            await conn.execute(
                """
                INSERT INTO trendcraft_user_telegram(
                    user_id,
                    telegram_chat_id,
                    telegram_username,
                    telegram_display_name,
                    verified
                )
                VALUES(
                    $1::uuid,
                    $2,
                    $3,
                    $4,
                    $5
                )
                ON CONFLICT(user_id)
                DO UPDATE SET
                    telegram_chat_id = EXCLUDED.telegram_chat_id,
                    telegram_username = EXCLUDED.telegram_username,
                    telegram_display_name = EXCLUDED.telegram_display_name,
                    verified = EXCLUDED.verified,
                    updated_at = NOW()
                """,
                user_id,
                telegram_chat_id,
                telegram_username,
                telegram_display_name,
                verified,
            )

        except asyncpg.UniqueViolationError as exc:

            raise ValueError(
                "That Telegram chat is already connected to another user."
            ) from exc


async def get_telegram_identity(
    user_id: str,
) -> dict | None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        row = await conn.fetchrow(
            """
            SELECT
                telegram_chat_id,
                telegram_username,
                telegram_display_name,
                verified
            FROM trendcraft_user_telegram
            WHERE user_id = $1::uuid
            """,
            user_id,
        )

        if not row:
            return None

        return {
            "telegram_chat_id": row[
                "telegram_chat_id"
            ],
            "telegram_username": row[
                "telegram_username"
            ],
            "telegram_display_name": row[
                "telegram_display_name"
            ],
            "verified": row[
                "verified"
            ],
        }


async def remove_telegram_identity(
    user_id: str,
) -> None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            DELETE FROM trendcraft_user_telegram
            WHERE user_id = $1::uuid
            """,
            user_id,
        )


# ============================================================
# USER WATCHLIST
# ============================================================

async def get_user_watchlist(
    user_id: str,
) -> list[dict]:

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT
                id,
                symbol,
                timeframe,
                is_active,
                created_at
            FROM trendcraft_user_watchlist
            WHERE user_id = $1::uuid
              AND is_active = TRUE
            ORDER BY symbol, timeframe
            """,
            user_id,
        )

        return [
            {
                "id": str(row["id"]),
                "symbol": row["symbol"],
                "timeframe": row[
                    "timeframe"
                ],
                "is_active": row[
                    "is_active"
                ],
                "created_at": (
                    row["created_at"].isoformat()
                ),
            }
            for row in rows
        ]


async def add_to_user_watchlist(
    user_id: str,
    symbol: str,
    timeframe: str | None = None,
) -> dict:

    normalized_symbol = (
        symbol.strip().upper()
    )

    if not normalized_symbol:
        raise ValueError(
            "Symbol is required."
        )

    normalized_timeframe = (
        timeframe.strip().upper()
        if timeframe
        else None
    )

    pool = await get_pool()

    async with pool.acquire() as conn:

        row = await conn.fetchrow(
            """
            INSERT INTO trendcraft_user_watchlist(
                user_id,
                symbol,
                timeframe
            )
            VALUES(
                $1::uuid,
                $2,
                $3
            )
            ON CONFLICT(
                user_id,
                symbol,
                timeframe
            )
            DO UPDATE SET
                is_active = TRUE,
                updated_at = NOW()
            RETURNING
                id,
                symbol,
                timeframe,
                is_active
            """,
            user_id,
            normalized_symbol,
            normalized_timeframe,
        )

        return {
            "id": str(row["id"]),
            "symbol": row["symbol"],
            "timeframe": row[
                "timeframe"
            ],
            "is_active": row[
                "is_active"
            ],
        }


async def remove_from_user_watchlist(
    user_id: str,
    symbol: str,
    timeframe: str | None = None,
) -> None:

    normalized_symbol = (
        symbol.strip().upper()
    )

    normalized_timeframe = (
        timeframe.strip().upper()
        if timeframe
        else None
    )

    pool = await get_pool()

    async with pool.acquire() as conn:

        await conn.execute(
            """
            UPDATE trendcraft_user_watchlist
            SET
                is_active = FALSE,
                updated_at = NOW()
            WHERE user_id = $1::uuid
              AND symbol = $2
              AND (
                    timeframe = $3
                    OR (
                        timeframe IS NULL
                        AND $3 IS NULL
                    )
              )
            """,
            user_id,
            normalized_symbol,
            normalized_timeframe,
        )


# ============================================================
# USER SIGNAL HISTORY
# ============================================================

async def get_user_signal_history(
    user_id: str,
    limit: int = 50,
) -> list[dict]:

    safe_limit = max(
        1,
        min(int(limit), 100),
    )

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT
                id,
                source_signal_id,
                symbol,
                direction,
                status,
                confidence,
                entry,
                stop_loss,
                take_profit_1,
                take_profit_2,
                take_profit_3,
                risk_percent,
                message_sent,
                telegram_message_id,
                created_at
            FROM trendcraft_user_signals
            WHERE user_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id,
            safe_limit,
        )

        return [
            {
                "id": str(row["id"]),
                "source_signal_id": row[
                    "source_signal_id"
                ],
                "symbol": row["symbol"],
                "direction": row[
                    "direction"
                ],
                "status": row["status"],
                "confidence": (
                    float(row["confidence"])
                    if row["confidence"] is not None
                    else None
                ),
                "entry": row["entry"],
                "stop_loss": row[
                    "stop_loss"
                ],
                "take_profit_1": row[
                    "take_profit_1"
                ],
                "take_profit_2": row[
                    "take_profit_2"
                ],
                "take_profit_3": row[
                    "take_profit_3"
                ],
                "risk_percent": (
                    float(row["risk_percent"])
                    if row["risk_percent"] is not None
                    else None
                ),
                "message_sent": row[
                    "message_sent"
                ],
                "telegram_message_id": row[
                    "telegram_message_id"
                ],
                "created_at": (
                    row["created_at"].isoformat()
                ),
            }
            for row in rows
        ]


# ============================================================
# BROKER CONNECTION METADATA
# ============================================================

async def get_user_broker_connections(
    user_id: str,
) -> list[dict]:

    pool = await get_pool()

    async with pool.acquire() as conn:

        rows = await conn.fetch(
            """
            SELECT
                id,
                broker_name,
                platform,
                server,
                account_login,
                credential_ref,
                is_active,
                created_at,
                updated_at
            FROM trendcraft_broker_connections
            WHERE user_id = $1::uuid
            ORDER BY created_at DESC
            """,
            user_id,
        )

        return [
            {
                "id": str(row["id"]),
                "broker_name": row[
                    "broker_name"
                ],
                "platform": row[
                    "platform"
                ],
                "server": row[
                    "server"
                ],
                "account_login": row[
                    "account_login"
                ],
                "credential_ref": row[
                    "credential_ref"
                ],
                "is_active": row[
                    "is_active"
                ],
                "created_at": (
                    row["created_at"].isoformat()
                ),
                "updated_at": (
                    row["updated_at"].isoformat()
                ),
            }
            for row in rows
        ]