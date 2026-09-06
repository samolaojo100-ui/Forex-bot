import json
import os
import logging

logger = logging.getLogger(__name__)


# ============================================================
# File locations
# ============================================================

# /tmp persists longer than /app on Railway
SETTINGS_FILE = "/tmp/trendguard_settings.json"
AUTH_FILE = "/tmp/trendguard_authorized.json"
PENDING_FILE = "/tmp/trendguard_pending.json"


# ============================================================
# Trading balance settings
# ============================================================

def _load() -> dict:
    """
    Load user trading-balance settings.

    Returns:
        dict: Stored settings, or an empty dictionary if none exist.
    """
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict):
                return data

            logger.warning(
                "Settings file does not contain a valid dictionary."
            )

        except (json.JSONDecodeError, OSError) as e:
            logger.warning(
                f"Could not load settings: {e}"
            )

    return {}


def _save(data: dict):
    """
    Save user trading-balance settings.
    """
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    except OSError as e:
        logger.error(
            f"Could not save settings: {e}"
        )


def get_balance(chat_id: int):
    """
    Get the trading balance for a specific Telegram user.

    Priority:
        1. User-specific saved balance
        2. ACCOUNT_BALANCE environment variable
        3. None

    Args:
        chat_id: Telegram chat/user ID.

    Returns:
        float | None: Trading balance if available.
    """
    data = _load()

    val = data.get(str(chat_id))

    if val is not None:
        try:
            return float(val)

        except (TypeError, ValueError):
            logger.warning(
                f"Invalid saved balance for chat_id={chat_id}: {val}"
            )

    # Fallback for users who have not set an individual balance.
    env = os.environ.get("ACCOUNT_BALANCE")

    if env:
        try:
            return float(env)

        except (TypeError, ValueError):
            logger.warning(
                f"Invalid ACCOUNT_BALANCE environment variable: {env}"
            )

    return None


def set_balance(chat_id: int, balance: float):
    """
    Save a user's trading balance.

    Args:
        chat_id: Telegram chat/user ID.
        balance: Trading account balance.
    """
    data = _load()

    data[str(chat_id)] = float(balance)

    _save(data)


# ============================================================
# Access control
# ============================================================

def _load_auth() -> dict:
    """
    Load persisted authorization data.

    Expected format:

    {
        "approved": [
            "123456789",
            "987654321"
        ]
    }

    Returns:
        dict: Authorization data.
    """
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict):
                approved = data.get("approved", [])

                if not isinstance(approved, list):
                    approved = []

                return {
                    "approved": [
                        str(chat_id)
                        for chat_id in approved
                    ]
                }

            logger.warning(
                "Authorization file does not contain a valid dictionary."
            )

        except (json.JSONDecodeError, OSError) as e:
            logger.warning(
                f"Could not load authorization data: {e}"
            )

    return {"approved": []}


def _save_auth(data: dict):
    """
    Save authorization data.
    """
    try:
        with open(AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    except OSError as e:
        logger.error(
            f"Could not save authlist: {e}"
        )


def is_authorized(chat_id: int) -> bool:
    """
    Check whether a Telegram user is authorized.

    Authorization is based on the persisted approved-user list.

    Args:
        chat_id: Telegram chat/user ID.

    Returns:
        bool: True if the user is approved.
    """
    chat_id_str = str(chat_id)

    data = _load_auth()

    approved = data.get("approved", [])

    return chat_id_str in approved


def approve_user(chat_id: int):
    """
    Approve a Telegram user.

    The user is added to the persisted approved-user list
    and removed from the pending queue.
    """
    data = _load_auth()

    chat_id_str = str(chat_id)

    if chat_id_str not in data["approved"]:
        data["approved"].append(chat_id_str)
        _save_auth(data)

    # Remove the user from the pending queue if present.
    remove_pending(chat_id)


def revoke_user(chat_id: int):
    """
    Revoke a user's approval.

    Args:
        chat_id: Telegram chat/user ID.
    """
    data = _load_auth()

    chat_id_str = str(chat_id)

    if chat_id_str in data["approved"]:
        data["approved"].remove(chat_id_str)

        _save_auth(data)


def list_approved_users() -> list:
    """
    Return the list of approved Telegram chat IDs.

    Returns:
        list: Approved Telegram chat IDs as strings.
    """
    data = _load_auth()

    return data.get("approved", [])


# ============================================================
# Pending user queue
# ============================================================

"""
Each pending entry has the following structure:

{
    "id": 123456789,
    "name": "John",
    "username": "john"
}

Users are stored in order of arrival.
"""


def _load_pending() -> list:
    """
    Load the pending-user queue.

    Returns:
        list: Pending users.
    """
    if os.path.exists(PENDING_FILE):
        try:
            with open(PENDING_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, list):
                return data

            logger.warning(
                "Pending file does not contain a valid list."
            )

        except (json.JSONDecodeError, OSError) as e:
            logger.warning(
                f"Could not load pending list: {e}"
            )

    return []


def _save_pending(data: list):
    """
    Save the pending-user queue.
    """
    try:
        with open(PENDING_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    except OSError as e:
        logger.error(
            f"Could not save pending list: {e}"
        )


def add_pending(
    chat_id: int,
    name: str,
    username: str
):
    """
    Add a user to the pending queue if they are not already there.

    Args:
        chat_id: Telegram chat/user ID.
        name: Telegram display name.
        username: Telegram username.
    """
    pending = _load_pending()

    ids = [
        p.get("id")
        for p in pending
        if isinstance(p, dict)
    ]

    if chat_id not in ids:
        pending.append(
            {
                "id": chat_id,
                "name": name or "Unknown",
                "username": username or "none",
            }
        )

        _save_pending(pending)


def remove_pending(chat_id: int):
    """
    Remove a user from the pending queue.

    Args:
        chat_id: Telegram chat/user ID.
    """
    pending = _load_pending()

    pending = [
        p
        for p in pending
        if not isinstance(p, dict)
        or p.get("id") != chat_id
    ]

    _save_pending(pending)


def next_pending() -> dict | None:
    """
    Return the oldest pending user.

    Returns:
        dict | None:
            Oldest pending user, or None if the queue is empty.
    """
    pending = _load_pending()

    if not pending:
        return None

    return pending[0]


def list_pending() -> list:
    """
    Return all pending users.

    Returns:
        list: Pending users.
    """
    return _load_pending()