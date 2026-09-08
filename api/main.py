"""
TrendGuard AI — FastAPI Backend

Public, read-only endpoints (unchanged from before):

    GET /                      basic info
    GET /health                health check
    GET /signals/latest        recent signals (last 30 min)
    GET /stats                 dashboard statistics
    GET /signals/history       full signal history

Owner-only, authenticated endpoints (new):

    GET  /owner/status                          automation + balance + daily count
    POST /owner/automation                      turn automation on/off
    POST /owner/balance                         set owner's trading balance
    GET  /owner/pending-approvals               trades awaiting manual approval
    POST /owner/pending-approvals/{token}/approve
    POST /owner/pending-approvals/{token}/reject
    GET  /owner/executions                      live-execution audit log
    GET  /owner/mt5-status                      MT5 package/terminal connectivity

============================================================
AUTH
============================================================

Every /owner/* endpoint requires a header:

    X-API-Key: <value of the OWNER_API_KEY environment variable>

There is no login flow, no sessions, no per-endpoint permissions --
this is a single shared secret for a single owner, matching the
single-MT5-account architecture everywhere else in this project. Set
OWNER_API_KEY in Railway/`.env` to something long and random before
deploying the dashboard. Without it set, all /owner/* endpoints
return 500 rather than silently allowing access.

IMPORTANT: this key can turn on live automated trading and approve
real orders. Treat it like a password, not a URL parameter -- it is
only ever read from a request header here, never logged, never
accepted as a query string.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import FastAPI, Query, Header, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import OWNER_CHAT_ID

from db import (
    get_history,
    get_outcome_stats,
    get_stats,
    get_automation_enabled,
    set_automation_enabled,
    get_automated_decision_count_today,
    get_recent_automated_executions,
    init_db,
)

from user_settings import (
    get_balance,
    set_balance,
)

from pending_approvals import (
    get_pending_approval,
    list_pending_approvals,
    remove_pending_approval,
)

from execution.execution_manager import ExecutionManager
from execution.decision_engine import execute_manual_approval, get_daily_limit
from execution.mt5_validator import mt5_status


app = FastAPI(
    title="TrendGuard AI API",
    version="0.4.0",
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
# AUTH
# ============================================================

OWNER_API_KEY = os.environ.get("OWNER_API_KEY")


async def require_owner_key(
    x_api_key: str | None = Header(default=None),
) -> None:

    if not OWNER_API_KEY:
        raise HTTPException(
            status_code=500,
            detail=(
                "OWNER_API_KEY is not configured on the server. "
                "Owner endpoints are disabled until it is set."
            ),
        )

    if not x_api_key or x_api_key != OWNER_API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid X-API-Key header.",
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


# ============================================================
# OWNER: STATUS
# ============================================================

@app.get(
    "/owner/status",
    dependencies=[Depends(require_owner_key)],
)
async def owner_status():
    """
    Automation on/off, current balance, and today's automated
    decision usage against the tier limit.
    """

    automation_enabled = await get_automation_enabled(OWNER_CHAT_ID)

    balance = get_balance(int(OWNER_CHAT_ID))

    daily_limit = get_daily_limit(balance) if balance else 0

    count_today = await get_automated_decision_count_today(OWNER_CHAT_ID)

    return {
        "automation_enabled": automation_enabled,
        "balance": balance,
        "daily_limit": daily_limit,
        "automated_decisions_today": count_today,
        "mt5": mt5_status(),
    }


# ============================================================
# OWNER: MT5 CONNECTIVITY
# ============================================================

@app.get(
    "/owner/mt5-status",
    dependencies=[Depends(require_owner_key)],
)
async def owner_mt5_status():
    """
    Whether the MetaTrader5 Python package / terminal is reachable
    from wherever this API process is running.

    NOTE: if the API and the scheduler/bot run as separate processes
    (e.g. two Railway services), this reflects the API process's own
    MT5 connectivity, which may differ from the bot's.
    """

    return mt5_status()


# ============================================================
# OWNER: AUTOMATION TOGGLE
# ============================================================

class AutomationUpdate(BaseModel):
    enabled: bool


@app.post(
    "/owner/automation",
    dependencies=[Depends(require_owner_key)],
)
async def owner_set_automation(body: AutomationUpdate):

    await set_automation_enabled(OWNER_CHAT_ID, body.enabled)

    balance = get_balance(int(OWNER_CHAT_ID))
    daily_limit = get_daily_limit(balance) if balance else 0

    return {
        "automation_enabled": body.enabled,
        "balance": balance,
        "daily_limit": daily_limit,
    }


# ============================================================
# OWNER: BALANCE
# ============================================================

class BalanceUpdate(BaseModel):
    balance: float


@app.post(
    "/owner/balance",
    dependencies=[Depends(require_owner_key)],
)
async def owner_set_balance(body: BalanceUpdate):

    if body.balance < 1:
        raise HTTPException(
            status_code=400,
            detail="Balance must be at least $1.",
        )

    set_balance(int(OWNER_CHAT_ID), body.balance)

    return {
        "balance": body.balance,
        "daily_limit": get_daily_limit(body.balance),
    }


# ============================================================
# OWNER: PENDING APPROVALS
# ============================================================

def _serialize_trade(trade) -> dict:
    """
    Turn a signal/trade object into a JSON-friendly dict for the
    dashboard. Only includes fields that are safe/useful to display
    -- not the raw MT5ValidationResult object.
    """

    validation = getattr(trade, "mt5_validation", None)

    return {
        "pair": getattr(trade, "pair", getattr(trade, "symbol", None)),
        "direction": getattr(trade, "direction", None),
        "confidence": getattr(trade, "confidence", None),
        "entry": getattr(trade, "entry", None),
        "stop_loss": getattr(trade, "sl", getattr(trade, "stop_loss", None)),
        "take_profit": getattr(trade, "tp1", getattr(trade, "take_profit", None)),
        "lot_size": getattr(trade, "safe_lot_size", None),
        "risk_usd": getattr(trade, "risk_usd", None),
        "broker_symbol": getattr(trade, "broker_symbol", None),
        "dry_run_approved": (
            bool(getattr(validation, "approved", False))
            if validation is not None
            else False
        ),
    }


@app.get(
    "/owner/pending-approvals",
    dependencies=[Depends(require_owner_key)],
)
async def owner_pending_approvals():

    pending = list_pending_approvals()

    return {
        "count": len(pending),
        "approvals": [
            {
                "token": token,
                "chat_id": entry["chat_id"],
                "balance": entry["balance"],
                "created_at": entry["created_at"],
                "trade": _serialize_trade(entry["trade"]),
            }
            for token, entry in pending.items()
        ],
    }


@app.post(
    "/owner/pending-approvals/{token}/approve",
    dependencies=[Depends(require_owner_key)],
)
async def owner_approve_pending(token: str):

    entry = get_pending_approval(token)

    if entry is None:
        raise HTTPException(
            status_code=404,
            detail="Approval not found or expired.",
        )

    chat_id = entry["chat_id"]
    trade = entry["trade"]
    balance = entry["balance"]

    # Deferred import: scheduler.py does not import main.py, so this
    # is safe at call time and avoids a circular import at startup
    # if main.py were ever imported by scheduler.py in the future.
    from scheduler import _build_execution_context

    profile, account = _build_execution_context(balance)
    manager = ExecutionManager(profile=profile, account=account)

    decision = await execute_manual_approval(trade, chat_id, manager)

    remove_pending_approval(token)

    return {
        "outcome": decision.outcome,
        "reason": decision.reason,
        "ticket": (
            getattr(decision.order_result, "ticket", None)
            if decision.order_result
            else None
        ),
    }


@app.post(
    "/owner/pending-approvals/{token}/reject",
    dependencies=[Depends(require_owner_key)],
)
async def owner_reject_pending(token: str):

    entry = get_pending_approval(token)

    if entry is None:
        raise HTTPException(
            status_code=404,
            detail="Approval not found or expired.",
        )

    remove_pending_approval(token)

    return {"outcome": "REJECTED"}


# ============================================================
# OWNER: EXECUTION AUDIT LOG
# ============================================================

@app.get(
    "/owner/executions",
    dependencies=[Depends(require_owner_key)],
)
async def owner_executions(
    limit: int = Query(default=50, ge=1, le=200),
):

    executions = await get_recent_automated_executions(limit)

    return {
        "count": len(executions),
        "executions": executions,
    }