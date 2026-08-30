from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from db import init_db, get_stats, get_history


app = FastAPI(
    title="TrendGuard AI API",
    version="0.1.0",
)


# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# STARTUP
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def on_startup():
    """
    Initialize the PostgreSQL connection/table when the API starts.
    """
    await init_db()


# ---------------------------------------------------------------------------
# HEALTH
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "ok"
    }


# ---------------------------------------------------------------------------
# LATEST SIGNALS
# ---------------------------------------------------------------------------

@app.get("/signals/latest")
async def latest_signals(
    limit: int = Query(default=20, ge=1, le=100)
):
    """
    Return the most recently saved qualifying signals.

    IMPORTANT:
    This endpoint intentionally does NOT fetch Twelve Data
    or run the signal engine.

    Market scanning is handled by the persistent Railway bot/scheduler.
    Vercel only reads the persisted signals from PostgreSQL.
    """

    signals = await get_history(limit)

    return {
        "count": len(signals),
        "signals": signals,
    }


# ---------------------------------------------------------------------------
# STATS
# ---------------------------------------------------------------------------

@app.get("/stats")
async def stats():
    """
    Aggregate statistics from saved signals.
    """
    return await get_stats()


# ---------------------------------------------------------------------------
# SIGNAL HISTORY
# ---------------------------------------------------------------------------

@app.get("/signals/history")
async def history(
    limit: int = Query(default=50, ge=1, le=200)
):
    """
    Return saved signals, newest first.

    ?limit=N
    Maximum: 200
    """

    signals = await get_history(limit)

    return {
        "count": len(signals),
        "signals": signals,
    }