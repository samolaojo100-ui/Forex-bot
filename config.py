"""
TrendGuard AI — Central Configuration

Central configuration for:
- Twelve Data
- Telegram
- PostgreSQL
- MT5
- Market scanning
- Signal engine
- Session manager
- WATCH / QUALIFIED lifecycle
- Risk management
- Scheduler
- TrendCraft authentication

IMPORTANT:
- Secrets belong in .env.
- Never hard-code API keys, passwords, JWT secrets, or Telegram tokens.
- Automatic MT5 execution is disabled by default.
- The manual MVP must not call MT5 order_send().
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


# ============================================================================
# ENVIRONMENT
# ============================================================================

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
else:
    load_dotenv()


# ============================================================================
# HELPERS
# ============================================================================

def _get_env(
    name: str,
    default: str | None = None,
) -> str | None:
    """Read an environment variable safely."""
    value = os.getenv(name, default)

    if value is None:
        return default

    value = value.strip()

    return value if value else default


def _get_bool(
    name: str,
    default: bool = False,
) -> bool:
    """Read a boolean environment variable."""
    value = _get_env(name)

    if value is None:
        return default

    return value.lower() in {
        "1",
        "true",
        "yes",
        "y",
        "on",
        "enabled",
    }


def _get_int(
    name: str,
    default: int | None = None,
) -> int | None:
    """Read an integer environment variable."""
    value = _get_env(name)

    if value is None:
        return default

    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _get_float(
    name: str,
    default: float | None = None,
) -> float | None:
    """Read a float environment variable."""
    value = _get_env(name)

    if value is None:
        return default

    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ============================================================================
# SERVICE CONFIGURATION
# ============================================================================

TWELVEDATA_API_KEY = _get_env(
    "TWELVEDATA_API_KEY",
)

DATABASE_URL = _get_env(
    "DATABASE_URL",
)


# ============================================================================
# TELEGRAM CONFIGURATION
# ============================================================================

# The current .env uses BOT_TOKEN.
#
# TELEGRAM_BOT_TOKEN is preferred if it exists, while BOT_TOKEN is supported
# for compatibility with the existing project.
TELEGRAM_BOT_TOKEN = (
    _get_env("TELEGRAM_BOT_TOKEN")
    or _get_env("BOT_TOKEN")
)

OWNER_CHAT_ID = _get_env(
    "OWNER_CHAT_ID",
)

OWNER_USERNAME = _get_env(
    "OWNER_USERNAME",
)

GROUP_CHAT_ID = _get_env(
    "GROUP_CHAT_ID",
)

CHAT_IDS_RAW = _get_env(
    "CHAT_IDS",
    "",
)

CHAT_IDS: list[str] = []

if CHAT_IDS_RAW:
    CHAT_IDS = [
        chat_id.strip()
        for chat_id in CHAT_IDS_RAW.split(",")
        if chat_id.strip()
    ]

if OWNER_CHAT_ID and OWNER_CHAT_ID not in CHAT_IDS:
    CHAT_IDS.insert(0, OWNER_CHAT_ID)


# ============================================================================
# MARKET UNIVERSE
# ============================================================================

FOREX_PAIRS = [
    "EUR/USD",
    "GBP/USD",
    "USD/JPY",
]

COMMODITY_PAIRS = [
    "XAU/USD",
]

CRYPTO_PAIRS = [
    "BTC/USD",
]

# XAG/USD intentionally excluded.
#
# Twelve Data returned HTTP 404 for XAG/USD during validation.
#
# Active scanner universe:
# EUR/USD
# GBP/USD
# USD/JPY
# XAU/USD
# BTC/USD

ALL_PAIRS = (
    FOREX_PAIRS
    + COMMODITY_PAIRS
    + CRYPTO_PAIRS
)


# ============================================================================
# TIMEFRAMES
# ============================================================================

TIMEFRAMES = [
    "15min",
    "1h",
    "4h",
    "1day",
]


# ============================================================================
# SESSION MANAGER
# ============================================================================
#
# These names are required by the existing session_manager.py:
#
#     SESSIONS
#     SESSION_OVERLAPS
#     AUTO_SIGNAL_INTERVAL
#
# Times are UTC.
#

SESSIONS = {
    "ASIA": {
        "start": "00:00",
        "end": "08:00",
    },
    "LONDON": {
        "start": "08:00",
        "end": "16:00",
    },
    "NEW_YORK": {
        "start": "13:00",
        "end": "21:00",
    },
}

SESSION_OVERLAPS = {
    "LONDON_NEWYORK": {
        "start": "13:00",
        "end": "16:00",
    },
}

AUTO_SIGNAL_INTERVAL = _get_int(
    "AUTO_SIGNAL_INTERVAL",
    60,
)


# ============================================================================
# SESSION HOURS
# ============================================================================
#
# These are retained for the newer scheduler/session logic.
#

TOKYO_START_HOUR = 0
TOKYO_END_HOUR = 7

LONDON_START_HOUR = 7
LONDON_END_HOUR = 12

OVERLAP_START_HOUR = 12
OVERLAP_END_HOUR = 16

NEW_YORK_START_HOUR = 16
NEW_YORK_END_HOUR = 21

DEAD_START_HOUR = 21
DEAD_END_HOUR = 24


# ============================================================================
# SESSION PAIRS
# ============================================================================

TOKYO_PAIRS = [
    "USD/JPY",
    "XAU/USD",
    "BTC/USD",
]

LONDON_PAIRS = [
    "EUR/USD",
    "GBP/USD",
    "XAU/USD",
    "BTC/USD",
]

OVERLAP_PAIRS = ALL_PAIRS.copy()

NEW_YORK_PAIRS = [
    "EUR/USD",
    "GBP/USD",
    "USD/JPY",
    "XAU/USD",
    "BTC/USD",
]

DEAD_PAIRS = [
    "XAU/USD",
    "BTC/USD",
]


# ============================================================================
# ALWAYS-ON MARKETS
# ============================================================================

ALWAYS_ON = [
    "XAU/USD",
    "BTC/USD",
]


# ============================================================================
# SIGNAL CONFIDENCE
# ============================================================================

WATCH_MIN_CONFIDENCE = _get_float(
    "WATCH_MIN_CONFIDENCE",
    60.0,
)

QUALIFIED_CONFIDENCE = _get_float(
    "QUALIFIED_CONFIDENCE",
    75.0,
)

MIN_CONFIDENCE_TO_SHOW = _get_float(
    "MIN_CONFIDENCE_TO_SHOW",
    70.0,
)

GROUP_MIN_CONFIDENCE = _get_float(
    "GROUP_MIN_CONFIDENCE",
    75.0,
)

MIN_QUALIFIED_CONFIDENCE = _get_float(
    "MIN_QUALIFIED_CONFIDENCE",
    75.0,
)

CONFIDENCE_THRESHOLD = _get_float(
    "CONFIDENCE_THRESHOLD",
    70.0,
)


# ============================================================================
# WATCH SETUP
# ============================================================================

WATCH_MAX_AGE_HOURS = _get_float(
    "WATCH_MAX_AGE_HOURS",
    12.0,
)


# ============================================================================
# SIGNAL ENGINE
# ============================================================================

RISK_PERCENT = _get_float(
    "RISK_PERCENT",
    1.0,
)

DEFAULT_RR_RATIO = _get_float(
    "DEFAULT_RR_RATIO",
    2.0,
)

MIN_CONFLUENCE = _get_int(
    "MIN_CONFLUENCE",
    3,
)

REQUIRE_MTF_ALIGNED = _get_bool(
    "REQUIRE_MTF_ALIGNED",
    default=True,
)


# ============================================================================
# RISK MANAGEMENT
# ============================================================================

DEFAULT_RISK_PERCENT = _get_float(
    "DEFAULT_RISK_PERCENT",
    RISK_PERCENT,
)

MIN_RISK_PERCENT = _get_float(
    "MIN_RISK_PERCENT",
    0.1,
)

MAX_RISK_PERCENT = _get_float(
    "MAX_RISK_PERCENT",
    2.0,
)


# ============================================================================
# TRADING ACCOUNT
# ============================================================================

ACCOUNT_CURRENCY = _get_env(
    "ACCOUNT_CURRENCY",
    "USD",
)

TRADING_MODE = _get_env(
    "TRADING_MODE",
    "demo",
)

BROKER_NAME = _get_env(
    "BROKER_NAME",
    "",
)

BROKER_PLATFORM = _get_env(
    "BROKER_PLATFORM",
    "MT5",
)

BROKER_ENABLED = _get_bool(
    "BROKER_ENABLED",
    default=False,
)


# ============================================================================
# MT5
# ============================================================================

MT5_LOGIN = _get_int(
    "MT5_LOGIN",
)

MT5_PASSWORD = _get_env(
    "MT5_PASSWORD",
)

MT5_SERVER = _get_env(
    "MT5_SERVER",
)

MT5_TERMINAL_PATH = _get_env(
    "MT5_TERMINAL_PATH",
)


# ============================================================================
# EXECUTION SAFETY
# ============================================================================

# CRITICAL:
#
# Automatic execution is OFF.
#
# The current MVP should validate:
#
# signal
#   ↓
# risk
#   ↓
# margin
#   ↓
# order_check()
#
# but must NOT call:
#
# MT5 order_send()
#

AUTO_EXECUTION_ENABLED = _get_bool(
    "AUTO_EXECUTION_ENABLED",
    default=False,
)

EXECUTION_ENABLED = AUTO_EXECUTION_ENABLED


# ============================================================================
# SCHEDULER
# ============================================================================

BROAD_SCAN_MINUTES = _get_int(
    "BROAD_SCAN_MINUTES",
    30,
)

WATCH_MONITOR_MINUTES = _get_int(
    "WATCH_MONITOR_MINUTES",
    15,
)

OUTCOME_MONITOR_MINUTES = _get_int(
    "OUTCOME_MONITOR_MINUTES",
    5,
)


# ============================================================================
# TWELVE DATA QUOTA
# ============================================================================

TWELVEDATA_MAX_PER_MINUTE = _get_int(
    "TWELVEDATA_MAX_PER_MINUTE",
    8,
)

TWELVEDATA_DAILY_CREDIT_LIMIT = _get_int(
    "TWELVEDATA_DAILY_CREDIT_LIMIT",
    800,
)

TWELVEDATA_DAILY_SAFE_BUDGET = _get_int(
    "TWELVEDATA_DAILY_SAFE_BUDGET",
    650,
)


# ============================================================================
# DATABASE POOL
# ============================================================================

DATABASE_MIN_POOL_SIZE = _get_int(
    "DATABASE_MIN_POOL_SIZE",
    1,
)

DATABASE_MAX_POOL_SIZE = _get_int(
    "DATABASE_MAX_POOL_SIZE",
    5,
)


# ============================================================================
# TRENDCRAFT AUTH
# ============================================================================

TRENDCRAFT_JWT_SECRET = _get_env(
    "TRENDCRAFT_JWT_SECRET",
)

TRENDCRAFT_JWT_TTL_HOURS = _get_float(
    "TRENDCRAFT_JWT_TTL_HOURS",
    24.0,
)


# ============================================================================
# FRONTEND
# ============================================================================

VITE_API_BASE_URL = _get_env(
    "VITE_API_BASE_URL",
)


# ============================================================================
# CONFIG VALIDATION
# ============================================================================

def validate_config() -> list[str]:
    """
    Return missing critical configuration names.

    Secret values are never returned.
    """
    missing: list[str] = []

    if not TWELVEDATA_API_KEY:
        missing.append("TWELVEDATA_API_KEY")

    if not TELEGRAM_BOT_TOKEN:
        missing.append(
            "TELEGRAM_BOT_TOKEN / BOT_TOKEN"
        )

    if not DATABASE_URL:
        missing.append("DATABASE_URL")

    return missing


def print_config_warnings() -> None:
    """
    Print safe configuration warnings.
    """
    for variable in validate_config():
        print(
            f"WARNING: {variable} is not configured."
        )


# ============================================================================
# SAFE CONFIG SUMMARY
# ============================================================================

def get_config_summary() -> dict:
    """
    Return a configuration summary without exposing secrets.
    """
    return {
        # Services
        "twelvedata_configured": bool(
            TWELVEDATA_API_KEY
        ),
        "telegram_configured": bool(
            TELEGRAM_BOT_TOKEN
        ),
        "database_configured": bool(
            DATABASE_URL
        ),

        # Telegram
        "owner_chat_configured": bool(
            OWNER_CHAT_ID
        ),
        "group_chat_configured": bool(
            GROUP_CHAT_ID
        ),

        # Markets
        "pairs": ALL_PAIRS.copy(),
        "pair_count": len(ALL_PAIRS),

        "forex_pairs": FOREX_PAIRS.copy(),
        "commodity_pairs": COMMODITY_PAIRS.copy(),
        "crypto_pairs": CRYPTO_PAIRS.copy(),

        # Timeframes
        "timeframes": TIMEFRAMES.copy(),

        # Sessions
        "sessions": SESSIONS.copy(),
        "session_overlaps": SESSION_OVERLAPS.copy(),
        "auto_signal_interval": AUTO_SIGNAL_INTERVAL,

        # Trading
        "trading_mode": TRADING_MODE,
        "broker_name": BROKER_NAME,
        "broker_platform": BROKER_PLATFORM,
        "broker_enabled": BROKER_ENABLED,

        # MT5
        "mt5_login_configured": bool(
            MT5_LOGIN
        ),
        "mt5_password_configured": bool(
            MT5_PASSWORD
        ),
        "mt5_server_configured": bool(
            MT5_SERVER
        ),
        "mt5_terminal_configured": bool(
            MT5_TERMINAL_PATH
        ),

        # Signal engine
        "risk_percent": RISK_PERCENT,
        "default_rr_ratio": DEFAULT_RR_RATIO,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "min_confluence": MIN_CONFLUENCE,
        "require_mtf_aligned": REQUIRE_MTF_ALIGNED,

        # Confidence
        "watch_min_confidence": (
            WATCH_MIN_CONFIDENCE
        ),
        "qualified_confidence": (
            QUALIFIED_CONFIDENCE
        ),

        # Execution
        "auto_execution_enabled": (
            AUTO_EXECUTION_ENABLED
        ),

        # Scheduler
        "broad_scan_minutes": (
            BROAD_SCAN_MINUTES
        ),
        "watch_monitor_minutes": (
            WATCH_MONITOR_MINUTES
        ),
        "outcome_monitor_minutes": (
            OUTCOME_MONITOR_MINUTES
        ),

        # Twelve Data
        "twelvedata_max_per_minute": (
            TWELVEDATA_MAX_PER_MINUTE
        ),
        "twelvedata_daily_credit_limit": (
            TWELVEDATA_DAILY_CREDIT_LIMIT
        ),
        "twelvedata_daily_safe_budget": (
            TWELVEDATA_DAILY_SAFE_BUDGET
        ),
    }


# ============================================================================
# STARTUP VALIDATION
# ============================================================================

print_config_warnings()


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = [
    # Environment
    "BASE_DIR",
    "ENV_FILE",

    # Services
    "TWELVEDATA_API_KEY",
    "DATABASE_URL",

    # Telegram
    "TELEGRAM_BOT_TOKEN",
    "OWNER_CHAT_ID",
    "OWNER_USERNAME",
    "GROUP_CHAT_ID",
    "CHAT_IDS",

    # Markets
    "FOREX_PAIRS",
    "COMMODITY_PAIRS",
    "CRYPTO_PAIRS",
    "ALL_PAIRS",

    # Timeframes
    "TIMEFRAMES",

    # Session manager
    "SESSIONS",
    "SESSION_OVERLAPS",
    "AUTO_SIGNAL_INTERVAL",

    # Session hours
    "TOKYO_START_HOUR",
    "TOKYO_END_HOUR",
    "LONDON_START_HOUR",
    "LONDON_END_HOUR",
    "OVERLAP_START_HOUR",
    "OVERLAP_END_HOUR",
    "NEW_YORK_START_HOUR",
    "NEW_YORK_END_HOUR",
    "DEAD_START_HOUR",
    "DEAD_END_HOUR",

    # Session pairs
    "TOKYO_PAIRS",
    "LONDON_PAIRS",
    "OVERLAP_PAIRS",
    "NEW_YORK_PAIRS",
    "DEAD_PAIRS",

    # Always-on
    "ALWAYS_ON",

    # Confidence
    "WATCH_MIN_CONFIDENCE",
    "QUALIFIED_CONFIDENCE",
    "MIN_CONFIDENCE_TO_SHOW",
    "GROUP_MIN_CONFIDENCE",
    "MIN_QUALIFIED_CONFIDENCE",
    "CONFIDENCE_THRESHOLD",

    # Watch
    "WATCH_MAX_AGE_HOURS",

    # Signal engine
    "RISK_PERCENT",
    "DEFAULT_RR_RATIO",
    "MIN_CONFLUENCE",
    "REQUIRE_MTF_ALIGNED",

    # Risk
    "DEFAULT_RISK_PERCENT",
    "MIN_RISK_PERCENT",
    "MAX_RISK_PERCENT",

    # Trading
    "ACCOUNT_CURRENCY",
    "TRADING_MODE",
    "BROKER_NAME",
    "BROKER_PLATFORM",
    "BROKER_ENABLED",

    # MT5
    "MT5_LOGIN",
    "MT5_PASSWORD",
    "MT5_SERVER",
    "MT5_TERMINAL_PATH",

    # Execution
    "AUTO_EXECUTION_ENABLED",
    "EXECUTION_ENABLED",

    # Scheduler
    "BROAD_SCAN_MINUTES",
    "WATCH_MONITOR_MINUTES",
    "OUTCOME_MONITOR_MINUTES",

    # Twelve Data
    "TWELVEDATA_MAX_PER_MINUTE",
    "TWELVEDATA_DAILY_CREDIT_LIMIT",
    "TWELVEDATA_DAILY_SAFE_BUDGET",

    # Database
    "DATABASE_MIN_POOL_SIZE",
    "DATABASE_MAX_POOL_SIZE",

    # TrendCraft
    "TRENDCRAFT_JWT_SECRET",
    "TRENDCRAFT_JWT_TTL_HOURS",

    # Frontend
    "VITE_API_BASE_URL",

    # Functions
    "validate_config",
    "print_config_warnings",
    "get_config_summary",
]