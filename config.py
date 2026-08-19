import os
from dotenv import load_dotenv

load_dotenv()


# ============================================================
# ENVIRONMENT / API
# ============================================================

BOT_TOKEN = (
    os.getenv("BOT_TOKEN", "")
    .strip()
)

TWELVEDATA_API_KEY = (
    os.getenv("TWELVEDATA_API_KEY", "")
    .strip()
)


# ============================================================
# DATABASE
# ============================================================

DATABASE_URL = (
    os.getenv("DATABASE_URL", "")
    .strip()
)


# ============================================================
# BOT OWNER
# ============================================================

OWNER_USERNAME = (
    os.getenv("OWNER_USERNAME", "")
    .strip()
    .lstrip("@")
)

_owner_chat_id_raw = (
    os.getenv("OWNER_CHAT_ID", "")
    .strip()
)

try:
    OWNER_CHAT_ID = (
        int(_owner_chat_id_raw)
        if _owner_chat_id_raw
        else 0
    )
except ValueError:
    OWNER_CHAT_ID = 0


# ============================================================
# ACCOUNT
# ============================================================

try:
    ACCOUNT_BALANCE = float(
        os.getenv(
            "ACCOUNT_BALANCE",
            "10000",
        )
    )
except (ValueError, TypeError):
    ACCOUNT_BALANCE = 10000.0


# ============================================================
# MARKET PAIRS
# ============================================================

ALL_PAIRS = [
    "EUR/USD",
    "GBP/USD",
    "USD/JPY",
    "AUD/USD",
    "USD/CAD",
    "USD/CHF",
    "NZD/USD",
    "XAU/USD",
]

CRYPTO_PAIRS = [
    "BTC/USD",
    "ETH/USD",
]


# ============================================================
# TIMEFRAMES
# ============================================================

TIMEFRAMES = [
    "15min",
    "1h",
    "4h",
    "1day",
]


# ============================================================
# INDICATORS
# ============================================================

EMA_FAST = 20
EMA_MID = 50
EMA_SLOW = 200

RSI = 14
ATR = 14


# ============================================================
# SIGNAL ENGINE
# ============================================================

RISK_PERCENT = 1.0

DEFAULT_RR_RATIO = 2.0

CONFIDENCE_THRESHOLD = 60

MIN_CONFLUENCE = 4

REQUIRE_MTF_ALIGNED = False


# ============================================================
# TRADING SESSIONS
# All times are UTC.
# ============================================================

SESSIONS = {
    "Sydney": {
        "start": 21,
        "end": 24,
    },

    "Tokyo": {
        "start": 0,
        "end": 9,
    },

    "London": {
        "start": 8,
        "end": 17,
    },

    "New York": {
        "start": 13,
        "end": 21,
    },
}


# ============================================================
# SESSION OVERLAPS
# ============================================================

SESSION_OVERLAPS = [
    {
        "name": "Tokyo/London Overlap",
        "start": 8,
        "end": 9,
    },

    {
        "name": "London/New York Overlap",
        "start": 13,
        "end": 17,
    },
]


# ============================================================
# AUTOMATIC SCANNING
# ============================================================

AUTO_SIGNAL_INTERVAL = 15


# ============================================================
# MARKET DATA
# ============================================================

OUTPUT_SIZE = 5000


# ============================================================
# VALIDATION
# ============================================================

if not BOT_TOKEN:
    print(
        "WARNING: BOT_TOKEN is not configured. "
        "Telegram bot startup will fail."
    )

if not OWNER_USERNAME:
    print(
        "WARNING: OWNER_USERNAME is not configured. "
        "Access-request messages may not work correctly."
    )

if not OWNER_CHAT_ID:
    print(
        "WARNING: OWNER_CHAT_ID is not configured. "
        "Owner approval notifications will not work."
    )

if not TWELVEDATA_API_KEY:
    print(
        "WARNING: TWELVEDATA_API_KEY is not configured. "
        "Live market-data requests will fail."
    )

if not DATABASE_URL:
    print(
        "WARNING: DATABASE_URL is not configured. "
        "Database features may not work correctly."
    )