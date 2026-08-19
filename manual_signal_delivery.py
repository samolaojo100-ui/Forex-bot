"""
TrendGuard AI — Manual Signal Delivery

Purpose
-------
Send a fully validated signal to approved Telegram users.

This module NEVER:
    - calls MetaTrader5.order_send()
    - opens a broker position
    - modifies a broker position

It only formats and sends Telegram messages.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from telegram import Bot
from telegram.constants import ParseMode


logger = logging.getLogger(
    "manual_signal_delivery"
)


# ============================================================
# APPROVED CHAT IDS
# ============================================================

def _parse_chat_ids(
    raw: str,
) -> list[int]:

    result: list[int] = []

    for token in raw.split(","):

        token = token.strip()

        if not token:
            continue

        try:
            chat_id = int(token)

        except ValueError:

            logger.warning(
                "Ignoring invalid Telegram chat ID: %r",
                token,
            )

            continue

        if chat_id not in result:

            result.append(chat_id)

    return result


def get_approved_chat_ids() -> list[int]:
    """
    Preferred configuration:

        TELEGRAM_APPROVED_CHAT_IDS=123456789,987654321

    Compatibility fallback:
        user_settings.list_approved_users()
    """

    raw = os.getenv(
        "TELEGRAM_APPROVED_CHAT_IDS",
        "",
    ).strip()

    if raw:

        return _parse_chat_ids(raw)

    # --------------------------------------------------------
    # Compatibility fallback.
    # --------------------------------------------------------

    try:

        from user_settings import (
            list_approved_users,
        )

        users = list_approved_users()

        result: list[int] = []

        for item in users:

            try:

                if isinstance(item, dict):

                    raw_id = (
                        item.get("chat_id")
                        or item.get("id")
                        or item.get("user_id")
                    )

                else:

                    raw_id = item

                if raw_id is None:
                    continue

                chat_id = int(
                    str(raw_id).strip()
                )

                if chat_id not in result:

                    result.append(chat_id)

            except (
                TypeError,
                ValueError,
            ):

                logger.warning(
                    "Ignoring invalid approved user: %r",
                    item,
                )

        return result

    except ImportError:

        logger.warning(
            "user_settings.py is unavailable and "
            "TELEGRAM_APPROVED_CHAT_IDS is not configured."
        )

        return []

    except Exception as exc:

        logger.error(
            "Could not load approved users: %s",
            exc,
            exc_info=True,
        )

        return []


# ============================================================
# SIGNAL EXTRACTION
# ============================================================

def _get(
    obj: Any,
    name: str,
    default: Any = None,
) -> Any:

    if obj is None:

        return default

    if isinstance(
        obj,
        dict,
    ):

        return obj.get(
            name,
            default,
        )

    return getattr(
        obj,
        name,
        default,
    )


def _float(
    obj: Any,
    name: str,
    default: float = 0.0,
) -> float:

    try:

        return float(
            _get(
                obj,
                name,
                default,
            )
            or default
        )

    except (
        TypeError,
        ValueError,
    ):

        return default


def _int(
    obj: Any,
    name: str,
    default: int = 0,
) -> int:

    try:

        return int(
            _get(
                obj,
                name,
                default,
            )
            or default
        )

    except (
        TypeError,
        ValueError,
    ):

        return default


def _text(
    obj: Any,
    name: str,
    default: str = "",
) -> str:

    value = _get(
        obj,
        name,
        default,
    )

    if value is None:

        return default

    return str(value)


# ============================================================
# MESSAGE HEADER
# ============================================================

def build_manual_signal_header(
    signal: Any,
    safety_result: Any | None = None,
) -> str:
    """
    Build the public header for a validated manual signal.

    Kept as a separate function because older tests and
    integrations import this function directly.

    The function is intentionally side-effect free.
    It never sends a Telegram message and never interacts
    with MT5.
    """

    pair = _text(
        signal,
        "pair",
    ).upper()

    direction = _text(
        signal,
        "direction",
    ).upper()

    confidence = _float(
        signal,
        "confidence",
    )

    return (
        "🚨 *TrendGuard AI — QUALIFIED SIGNAL*\n\n"
        f"💱 *{pair}*\n"
        f"📊 Direction: *{direction}*\n"
        f"🎯 Confidence: *{confidence:.0f}%*"
    )


# ============================================================
# FORMAT VALIDATED SIGNAL
# ============================================================

def build_manual_signal_message(
    signal: Any,
    safety_result: Any,
) -> str:

    pair = _text(
        signal,
        "pair",
    ).upper()

    direction = _text(
        signal,
        "direction",
    ).upper()

    confidence = _float(
        signal,
        "confidence",
    )

    confluence = _int(
        signal,
        "confluence",
    )

    entry = _float(
        signal,
        "entry",
    )

    sl = _float(
        signal,
        "sl",
    )

    tp1 = _float(
        signal,
        "tp1",
    )

    tp2 = _float(
        signal,
        "tp2",
    )

    tp3 = _float(
        signal,
        "tp3",
    )

    risk_percent = _float(
        safety_result,
        "risk_percent",
    )

    risk_amount = _float(
        safety_result,
        "risk_amount",
    )

    quantity = _float(
        safety_result,
        "quantity",
    )

    margin = _float(
        safety_result,
        "estimated_margin",
    )

    account_currency = _text(
        safety_result,
        "account_currency",
        "USD",
    )

    if not account_currency:

        account_currency = "USD"

    header = build_manual_signal_header(
        signal,
        safety_result,
    )

    return (
        f"{header}\n"
        f"🧩 Confluence: *{confluence}/8*\n\n"

        "📈 *TRADE LEVELS*\n"
        f"Entry: `{entry:.8f}`\n"
        f"Stop Loss: `{sl:.8f}`\n"
        f"TP1: `{tp1:.8f}`\n"
        f"TP2: `{tp2:.8f}`\n"
        f"TP3: `{tp3:.8f}`\n\n"

        "🛡 *RISK*\n"
        f"Risk: `{risk_percent:.2f}%`\n"
        f"Risk amount: "
        f"`{risk_amount:,.2f} {account_currency}`\n"
        f"Position size: `{quantity:.6f}`\n"
        f"Estimated margin: "
        f"`{margin:,.2f} {account_currency}`\n\n"

        "✅ Strategy qualification passed\n"
        "✅ Risk validation passed\n"
        "✅ MT5 order check passed\n\n"

        "👤 *MANUAL MODE*\n"
        "Apply the signal manually through your broker.\n\n"

        "⚠️ This message is informational and "
        "does not place a trade automatically."
    )


# ============================================================
# SEND TO ONE USER
# ============================================================

async def send_manual_signal(
    bot: Bot,
    chat_id: int,
    signal: Any,
    safety_result: Any,
) -> bool:

    try:

        message = build_manual_signal_message(
            signal,
            safety_result,
        )

        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=ParseMode.MARKDOWN,
        )

        logger.info(
            "Manual signal sent — "
            "chat_id=%s pair=%s direction=%s confidence=%.0f%%",
            chat_id,
            _text(
                signal,
                "pair",
            ),
            _text(
                signal,
                "direction",
            ),
            _float(
                signal,
                "confidence",
            ),
        )

        return True

    except Exception as exc:

        logger.error(
            "Manual signal delivery failed "
            "chat_id=%s: %s",
            chat_id,
            exc,
            exc_info=True,
        )

        return False


# ============================================================
# BROADCAST
# ============================================================

async def broadcast_manual_signal(
    bot: Bot,
    signal: Any,
    safety_result: Any,
) -> dict:

    chat_ids = get_approved_chat_ids()

    result = {
        "approved_users": len(chat_ids),
        "sent": 0,
        "failed": 0,
    }

    if not chat_ids:

        logger.warning(
            "No approved Telegram chat IDs configured."
        )

        return result

    for chat_id in chat_ids:

        success = await send_manual_signal(
            bot=bot,
            chat_id=chat_id,
            signal=signal,
            safety_result=safety_result,
        )

        if success:

            result["sent"] += 1

        else:

            result["failed"] += 1

    logger.info(
        "Manual broadcast complete — "
        "approved=%s sent=%s failed=%s",
        result["approved_users"],
        result["sent"],
        result["failed"],
    )

    return result