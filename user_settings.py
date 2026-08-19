import json
import os
import logging

logger = logging.getLogger(__name__)

# Local/temporary settings storage.
# NOTE: For production Railway persistence, move these to PostgreSQL later.
SETTINGS_FILE = os.getenv("SETTINGS_FILE", "/tmp/trendguard_settings.json")
AUTH_FILE = os.getenv("AUTH_FILE", "/tmp/trendguard_authorized.json")
PENDING_FILE = os.getenv("PENDING_FILE", "/tmp/trendguard_pending.json")


def _load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                value = json.load(f)
                return value
        except Exception as e:
            logger.warning("Could not load %s: %s", path, e)
    return default


def _save_json(path, data):
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return True
    except Exception as e:
        logger.error("Could not save %s: %s", path, e)
        return False


# ------------------------------------------------------------------
# BALANCE
# ------------------------------------------------------------------

def _load() -> dict:
    data = _load_json(SETTINGS_FILE, {})
    return data if isinstance(data, dict) else {}


def _save(data: dict):
    _save_json(SETTINGS_FILE, data)


def get_balance(chat_id: int):
    data = _load()
    value = data.get(str(chat_id))

    if value is not None:
        try:
            return float(value)
        except (TypeError, ValueError):
            pass

    env = os.environ.get("ACCOUNT_BALANCE")
    if env:
        try:
            return float(env)
        except (TypeError, ValueError):
            logger.warning("Invalid ACCOUNT_BALANCE environment value")

    return None


def set_balance(chat_id: int, balance: float):
    data = _load()
    data[str(chat_id)] = float(balance)
    _save(data)


# ------------------------------------------------------------------
# ACCESS CONTROL
# ------------------------------------------------------------------

def _load_auth() -> dict:
    data = _load_json(AUTH_FILE, {"approved": []})
    if not isinstance(data, dict):
        return {"approved": []}

    approved = data.get("approved", [])
    if not isinstance(approved, list):
        approved = []

    # Normalize IDs to strings so local/Railway config types cannot mismatch.
    data["approved"] = [str(x) for x in approved]
    return data


def _save_auth(data: dict):
    _save_json(AUTH_FILE, data)


def _owner_chat_id() -> str:
    """Read the owner ID directly from config and normalize it to a string."""
    try:
        from config import OWNER_CHAT_ID
        return str(OWNER_CHAT_ID).strip()
    except Exception as e:
        logger.error("Could not read OWNER_CHAT_ID from config: %s", e)
        return ""


def is_authorized(chat_id: int) -> bool:
    """Return True for the bot owner or a manually approved user."""
    chat_id_str = str(chat_id).strip()

    # The owner must never depend on AUTHORIZED_USERS being defined.
    owner_id = _owner_chat_id()
    if owner_id and chat_id_str == owner_id:
        return True

    data = _load_auth()
    return chat_id_str in data.get("approved", [])


def approve_user(chat_id: int):
    data = _load_auth()
    chat_id_str = str(chat_id).strip()

    if chat_id_str not in data["approved"]:
        data["approved"].append(chat_id_str)
        _save_auth(data)

    remove_pending(chat_id)


def revoke_user(chat_id: int):
    data = _load_auth()
    chat_id_str = str(chat_id).strip()

    if chat_id_str in data["approved"]:
        data["approved"].remove(chat_id_str)
        _save_auth(data)


def list_approved_users() -> list:
    return _load_auth().get("approved", [])


# ------------------------------------------------------------------
# PENDING ACCESS QUEUE
# ------------------------------------------------------------------

def _load_pending() -> list:
    data = _load_json(PENDING_FILE, [])
    return data if isinstance(data, list) else []


def _save_pending(data: list):
    _save_json(PENDING_FILE, data)


def add_pending(chat_id: int, name: str, username: str):
    pending = _load_pending()
    chat_id = int(chat_id)

    if any(str(p.get("id")) == str(chat_id) for p in pending):
        return

    pending.append({
        "id": chat_id,
        "name": name or "Unknown",
        "username": username or "none",
    })
    _save_pending(pending)


def remove_pending(chat_id: int):
    pending = _load_pending()
    chat_id_str = str(chat_id)
    pending = [p for p in pending if str(p.get("id")) != chat_id_str]
    _save_pending(pending)


def next_pending() -> dict | None:
    pending = _load_pending()
    return pending[0] if pending else None


def list_pending() -> list:
    return _load_pending()