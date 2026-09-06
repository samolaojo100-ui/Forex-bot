from datetime import datetime, timezone

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from db import (
    get_history,
    get_outcome_stats,
    get_stats,
    init_db,
)


app = FastAPI(
    title="TrendGuard AI API",
    version="0.3.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# STARTUP
# ============================================================

@app.on_event("startup")
async def on_startup():
    """
    Initialize the PostgreSQL database tables when the API starts.
    """
    await init_db()


# ============================================================
# ROOT
# ============================================================

@app.get("/")
async def root():
    """
    Basic API information.
    """
    return {
        "name": "TrendGuard AI API",
        "version": app.version,
        "status": "online",
        "docs": "/docs",
    }


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
async def health():
    """
    Basic API health check.
    """
    return {
        "status": "ok",
    }


# ============================================================
# RECENT / CURRENT SIGNALS
# ============================================================

@app.get("/signals/latest")
async def latest_signals(
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    )
):
    """
    Return recently generated signals.

    IMPORTANT:

    The API does not generate signals.

    The persistent scheduler generates and stores signals.

    This endpoint intentionally excludes old historical signals
    from the dashboard's current-signal view.

    A recent signal is NOT automatically considered tradeable.
    Tradeability requires fresh market validation, broker checks,
    risk validation, margin validation, and order_check().
    """

    signals = await get_history(limit)

    now = datetime.now(timezone.utc)

    recent_signals = []

    # Current-signal window.
    #
    # This is deliberately short so old database records do not
    # appear as current opportunities.
    current_signal_window_minutes = 30

    for signal in signals:

        created_at = signal.get("created_at")

        if created_at is None:
            continue

        # asyncpg normally returns an aware datetime for
        # TIMESTAMPTZ. Handle naive values defensively.
        if created_at.tzinfo is None:
            created_at = created_at.replace(
                tzinfo=timezone.utc
            )

        age_seconds = (
            now - created_at
        ).total_seconds()

        age_minutes = age_seconds / 60.0

        if (
            0 <= age_minutes
            <= current_signal_window_minutes
        ):
            signal = dict(signal)

            signal["signal_status"] = "RECENT"

            signal["age_minutes"] = round(
                age_minutes,
                1,
            )

            signal["tradeable"] = False

            signal["tradeability_status"] = (
                "Requires fresh market and broker validation"
            )

            recent_signals.append(signal)

    return {
        "count": len(recent_signals),
        "signals": recent_signals,
        "window_minutes": current_signal_window_minutes,
    }


# ============================================================
# DASHBOARD STATISTICS
# ============================================================

@app.get("/stats")
async def stats():
    """
    Return combined signal and outcome statistics
    for the frontend dashboard.
    """

    signal_stats = await get_stats()

    outcome_stats = await get_outcome_stats()

    return {
        # ----------------------------------------------------
        # SIGNAL STATISTICS
        # ----------------------------------------------------

        "total_signals": signal_stats.get(
            "total_signals",
            0,
        ),

        "last_24h": signal_stats.get(
            "last_24h",
            0,
        ),

        "avg_confidence": signal_stats.get(
            "avg_confidence",
            0,
        ),

        "by_direction": signal_stats.get(
            "by_direction",
            {},
        ),

        "by_asset_type": signal_stats.get(
            "by_asset_type",
            {},
        ),

        # ----------------------------------------------------
        # TRADE / OUTCOME STATISTICS
        # ----------------------------------------------------

        "total_trades": outcome_stats.get(
            "total",
            0,
        ),

        "active_trades": outcome_stats.get(
            "active",
            0,
        ),

        "wins": outcome_stats.get(
            "wins",
            0,
        ),

        "losses": outcome_stats.get(
            "losses",
            0,
        ),

        "win_rate": outcome_stats.get(
            "win_rate",
            0,
        ),

        "tp1_hits": outcome_stats.get(
            "tp1_hits",
            0,
        ),

        "tp2_hits": outcome_stats.get(
            "tp2_hits",
            0,
        ),

        "tp3_hits": outcome_stats.get(
            "tp3_hits",
            0,
        ),

        "average_r": outcome_stats.get(
            "average_r",
            0,
        ),
    }


# ============================================================
# SIGNAL HISTORY
# ============================================================

@app.get("/signals/history")
async def history(
    limit: int = Query(
        default=50,
        ge=1,
        le=200,
    )
):
    """
    Return the complete saved signal history,
    newest first.
    """

    signals = await get_history(limit)

    return {
        "count": len(signals),
        "signals": signals,
    }