"""
TrendCraft API

Current phase:
    - Multi-user authentication
    - Per-user settings
    - Per-user Telegram identity
    - Per-user watchlist
    - Per-user signal history endpoint
    - Per-user broker metadata
    - Existing shared development MT5 account
    - Automatic execution disabled

IMPORTANT:
    This API never calls MetaTrader5.order_send().
"""

from __future__ import annotations

import logging
import os

from contextlib import asynccontextmanager
from typing import Any

from dotenv import load_dotenv

load_dotenv()


# ============================================================
# FASTAPI
# ============================================================

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
)

from fastapi.middleware.cors import (
    CORSMiddleware,
)


# ============================================================
# PROJECT MODULES
# ============================================================

from broker_adapter import (
    create_mt5_adapter,
)

from db import (
    get_history,
    get_pool,
)

from setup_watcher import (
    get_qualified_setups,
    get_watched_setups,
    watcher_summary,
)

from trading_mode import (
    get_mode_config,
)

from trendcraft_auth import (
    current_user,
    router as auth_router,
)

from trendcraft_users import (
    UserRecord,
    get_telegram_identity,
    get_user_broker_connections,
    get_user_signal_history,
    get_user_watchlist,
    init_user_schema,
)


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s - "
        "%(name)s - "
        "%(levelname)s - "
        "%(message)s"
    ),
)

logger = logging.getLogger(
    "trendcraft_api"
)


# ============================================================
# CONFIG
# ============================================================

API_HOST = os.getenv(
    "TRENDCRAFT_API_HOST",
    "127.0.0.1",
)

try:

    API_PORT = int(
        os.getenv(
            "TRENDCRAFT_API_PORT",
            "8000",
        )
    )

except ValueError:

    API_PORT = 8000


# ============================================================
# LIFESPAN
# ============================================================

@asynccontextmanager
async def lifespan(
    app: FastAPI,
):

    logger.info(
        "Starting TrendCraft API..."
    )

    try:

        await get_pool()

        logger.info(
            "✅ Shared PostgreSQL pool ready"
        )

    except Exception as exc:

        logger.error(
            "❌ PostgreSQL pool initialization failed: %s",
            exc,
            exc_info=True,
        )

        raise

    try:

        await init_user_schema()

        logger.info(
            "✅ TrendCraft user schema initialized"
        )

    except Exception as exc:

        logger.error(
            "❌ TrendCraft user schema initialization failed: %s",
            exc,
            exc_info=True,
        )

        raise

    logger.info(
        "✅ TrendCraft API startup complete"
    )

    try:

        yield

    finally:

        logger.info(
            "TrendCraft API shutting down."
        )


# ============================================================
# APPLICATION
# ============================================================

app = FastAPI(
    title="TrendCraft API",
    version="0.3.0",
    description=(
        "TrendCraft multi-user backend API."
    ),
    lifespan=lifespan,
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# AUTH ROUTER
# ============================================================

app.include_router(
    auth_router
)


# ============================================================
# SERIALIZATION
# ============================================================

def serialize(
    value: Any,
) -> Any:

    if value is None:
        return None

    if hasattr(
        value,
        "isoformat",
    ):

        try:
            return value.isoformat()

        except Exception:
            pass

    if hasattr(
        value,
        "__dict__",
    ):

        try:

            return {
                str(key): serialize(item)
                for key, item
                in value.__dict__.items()
            }

        except Exception:
            pass

    if isinstance(
        value,
        dict,
    ):

        return {
            str(key): serialize(item)
            for key, item
            in value.items()
        }

    if isinstance(
        value,
        (list, tuple),
    ):

        return [
            serialize(item)
            for item in value
        ]

    return value


def serialize_user(
    user: UserRecord,
) -> dict:

    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "is_active": user.is_active,
        "trading_mode": user.trading_mode,
        "risk_percent": user.risk_percent,
        "preferred_currency": (
            user.preferred_currency
        ),
        "telegram_enabled": (
            user.telegram_enabled
        ),
    }


# ============================================================
# DEVELOPMENT MT5 ACCOUNT
# ============================================================

def read_mt5_account() -> dict:
    """
    Read the existing development MT5 account.

    No order is sent here.
    """

    adapter = (
        create_mt5_adapter()
    )

    try:

        if not adapter.connect():

            raise HTTPException(
                status_code=503,
                detail=(
                    "Could not connect to "
                    "MetaTrader 5."
                ),
            )

        account = (
            adapter.get_account()
        )

        return serialize(
            account
        )

    except HTTPException:

        raise

    except Exception as exc:

        logger.error(
            "MT5 account read failed: %s",
            exc,
            exc_info=True,
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "MetaTrader 5 account information "
                "is unavailable."
            ),
        )

    finally:

        try:
            adapter.disconnect()

        except Exception:
            pass


# ============================================================
# HEALTH
# ============================================================

@app.get(
    "/api/health"
)
async def health():

    try:

        mode = (
            get_mode_config()
        )

        return {
            "ok": True,
            "product": "TrendCraft",
            "version": app.version,
            "mode": mode.mode.value,
            "execution_enabled": (
                mode.execution_enabled
            ),
            "automatic_execution_enabled": False,
        }

    except Exception as exc:

        logger.error(
            "Health endpoint failed: %s",
            exc,
            exc_info=True,
        )

        return {
            "ok": False,
            "product": "TrendCraft",
            "version": app.version,
            "error": str(exc),
        }


# ============================================================
# DEVELOPMENT STATUS
# ============================================================

@app.get(
    "/api/development/status"
)
async def development_status():

    return {
        "product": "TrendCraft",
        "version": app.version,
        "phase": (
            "Multi-user data isolation foundation"
        ),
        "authentication": True,
        "user_settings": True,
        "user_telegram": True,
        "user_watchlist": True,
        "user_signal_history": True,
        "user_broker_metadata": True,
        "automatic_execution_enabled": False,
        "mt5_order_send_enabled": False,
        "user_specific_broker_accounts": False,
    }


# ============================================================
# CURRENT USER
# ============================================================

@app.get(
    "/api/user"
)
async def user_profile(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "user": serialize_user(
            user
        )
    }


# ============================================================
# ACCOUNT
# ============================================================

@app.get(
    "/api/account"
)
async def account(
    user: UserRecord = Depends(
        current_user
    ),
):

    data = (
        read_mt5_account()
    )

    return {
        "user_id": user.id,
        "login": data.get("login"),
        "account_type": data.get("account_type"),
        "balance": data.get("balance"),
        "equity": data.get("equity"),
        "margin": data.get("margin"),
        "margin_free": data.get("margin_free"),
        "leverage": data.get("leverage"),
        "currency": data.get("currency"),
        "server": data.get("server"),
        "company": data.get("company"),
        "trade_allowed": data.get("trade_allowed"),
    }


# ============================================================
# TRADING MODE
# ============================================================

@app.get(
    "/api/trading-mode"
)
async def trading_mode(
    user: UserRecord = Depends(
        current_user
    ),
):

    if user.trading_mode == "MANUAL":

        description = (
            "Manual mode — you decide whether to trade."
        )

    else:

        description = (
            "Automatic mode is configured "
            "but execution is disabled."
        )

    return {
        "user_id": user.id,
        "mode": user.trading_mode,
        "risk_percent": user.risk_percent,
        "preferred_currency": user.preferred_currency,
        "telegram_enabled": user.telegram_enabled,
        "execution_enabled": False,
        "automatic_execution_enabled": False,
        "description": description,
    }


# ============================================================
# EXISTING SHARED WATCHLIST
# ============================================================

@app.get(
    "/api/watchlist"
)
async def watchlist(
    user: UserRecord = Depends(
        current_user
    ),
):

    try:

        watched = [
            serialize(item)
            for item in get_watched_setups()
        ]

        qualified = [
            serialize(item)
            for item in get_qualified_setups()
        ]

        return {
            "user_id": user.id,
            "watched": watched,
            "qualified": qualified,
            "summary": watcher_summary(),
        }

    except Exception as exc:

        logger.error(
            "Shared watchlist read failed: %s",
            exc,
            exc_info=True,
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "TrendCraft watchlist is unavailable."
            ),
        )


# ============================================================
# PERSONAL WATCHLIST
# ============================================================

@app.get(
    "/api/my-watchlist"
)
async def my_watchlist(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "user_id": user.id,
        "watchlist": await get_user_watchlist(
            user.id
        ),
    }


# ============================================================
# EXISTING SHARED SIGNAL HISTORY
# ============================================================

@app.get(
    "/api/signals"
)
async def signals(
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    user: UserRecord = Depends(
        current_user
    ),
):

    try:

        rows = await get_history(
            limit
        )

        return {
            "user_id": user.id,
            "signals": [
                serialize(row)
                for row in rows
            ],
        }

    except Exception as exc:

        logger.error(
            "Shared signal history read failed: %s",
            exc,
            exc_info=True,
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Signal history is unavailable."
            ),
        )


# ============================================================
# PERSONAL SIGNAL HISTORY
# ============================================================

@app.get(
    "/api/my-signals"
)
async def my_signals(
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "user_id": user.id,
        "signals": await get_user_signal_history(
            user.id,
            limit=limit,
        ),
    }


# ============================================================
# PERSONAL TELEGRAM
# ============================================================

@app.get(
    "/api/my-telegram"
)
async def my_telegram(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "user_id": user.id,
        "telegram": await get_telegram_identity(
            user.id
        ),
    }


# ============================================================
# PERSONAL BROKERS
# ============================================================

@app.get(
    "/api/my-brokers"
)
async def my_brokers(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "user_id": user.id,
        "brokers": (
            await get_user_broker_connections(
                user.id
            )
        ),
    }


# ============================================================
# DASHBOARD
# ============================================================

@app.get(
    "/api/dashboard"
)
async def dashboard(
    user: UserRecord = Depends(
        current_user
    ),
):

    try:

        account_data = (
            read_mt5_account()
        )

        shared_watch_data = (
            await watchlist(
                user
            )
        )

        personal_watch_data = (
            await my_watchlist(
                user
            )
        )

        personal_signal_data = (
            await my_signals(
                limit=20,
                user=user,
            )
        )

        mode_data = (
            await trading_mode(
                user
            )
        )

        telegram_data = (
            await my_telegram(
                user
            )
        )

        return {
            "product": "TrendCraft",
            "version": app.version,

            "user": serialize_user(
                user
            ),

            "account": account_data,

            # Existing market scanner data.
            "market_monitor": {
                "watched": (
                    shared_watch_data[
                        "watched"
                    ]
                ),
                "qualified": (
                    shared_watch_data[
                        "qualified"
                    ]
                ),
                "summary": (
                    shared_watch_data[
                        "summary"
                    ]
                ),
            },

            # Personal user-owned data.
            "user_data": {
                "watchlist": (
                    personal_watch_data[
                        "watchlist"
                    ]
                ),
                "signals": (
                    personal_signal_data[
                        "signals"
                    ]
                ),
                "telegram": (
                    telegram_data[
                        "telegram"
                    ]
                ),
            },

            "trading_mode": mode_data,

            "automatic_execution_enabled": False,
        }

    except HTTPException:

        raise

    except Exception as exc:

        logger.error(
            "Dashboard request failed: %s",
            exc,
            exc_info=True,
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "TrendCraft dashboard data "
                "is unavailable."
            ),
        )


# ============================================================
# RUN DIRECTLY
# ============================================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "trendcraft_api:app",
        host=API_HOST,
        port=API_PORT,
        reload=False,
    )