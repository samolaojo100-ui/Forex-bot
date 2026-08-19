"""
TrendGuard AI — Trading Mode Manager

Supported modes:

    MANUAL
        Generate validated signals for the user.

    AUTOMATIC
        Future broker execution mode.

IMPORTANT:
    Automatic execution is intentionally DISABLED in this
    development phase.

This module never calls order_send().
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from enum import Enum


logger = logging.getLogger(
    "trading_mode"
)


# ============================================================
# ENUM
# ============================================================

class TradingMode(str, Enum):

    MANUAL = "MANUAL"

    AUTOMATIC = "AUTOMATIC"


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_MODE = TradingMode.MANUAL

# Hard safety switch.
#
# Keep this FALSE until the execution adapter has been fully
# implemented and tested independently.
AUTOMATIC_EXECUTION_ENABLED = False


# ============================================================
# MODE CONFIG
# ============================================================

@dataclass
class TradingModeConfig:

    mode: TradingMode

    execution_enabled: bool

    description: str


# ============================================================
# ENVIRONMENT
# ============================================================

def get_trading_mode() -> TradingMode:
    """
    Read TRADING_MODE from environment.

    Accepted:
        MANUAL
        AUTOMATIC
    """

    raw = os.getenv(
        "TRADING_MODE",
        DEFAULT_MODE.value,
    ).strip().upper()

    if raw == TradingMode.AUTOMATIC.value:

        return TradingMode.AUTOMATIC

    return TradingMode.MANUAL


# ============================================================
# CONFIG
# ============================================================

def get_mode_config() -> TradingModeConfig:

    mode = get_trading_mode()

    if mode == TradingMode.AUTOMATIC:

        if not AUTOMATIC_EXECUTION_ENABLED:

            return TradingModeConfig(
                mode=mode,
                execution_enabled=False,
                description=(
                    "AUTOMATIC mode selected, "
                    "but execution is disabled "
                    "during development."
                ),
            )

        return TradingModeConfig(
            mode=mode,
            execution_enabled=True,
            description=(
                "AUTOMATIC broker execution enabled."
            ),
        )

    return TradingModeConfig(
        mode=TradingMode.MANUAL,
        execution_enabled=False,
        description=(
            "Manual mode — validated signals "
            "are delivered to the user."
        ),
    )


# ============================================================
# MODE HELPERS
# ============================================================

def is_manual() -> bool:

    return (
        get_trading_mode()
        == TradingMode.MANUAL
    )


def is_automatic() -> bool:

    return (
        get_trading_mode()
        == TradingMode.AUTOMATIC
    )


def can_execute_automatically() -> bool:

    config = get_mode_config()

    return (
        config.mode
        == TradingMode.AUTOMATIC
        and
        config.execution_enabled
        and
        AUTOMATIC_EXECUTION_ENABLED
    )


# ============================================================
# VALIDATED SIGNAL ROUTING
# ============================================================

def route_validated_signal(
    signal,
    safety_result,
) -> dict:
    """
    Decide what should happen after a signal has passed the
    qualified/risk/MT5 order_check safety gate.

    This function does NOT execute the trade.
    """

    if not safety_result.passed:

        return {
            "action": "REJECT",
            "mode": get_trading_mode().value,
            "reason": safety_result.reason,
        }

    config = get_mode_config()

    # --------------------------------------------------------
    # MANUAL
    # --------------------------------------------------------

    if config.mode == TradingMode.MANUAL:

        return {
            "action": "SEND_SIGNAL",
            "mode": "MANUAL",
            "execution_enabled": False,
            "reason": (
                "Validated signal should be "
                "delivered to the user."
            ),
        }

    # --------------------------------------------------------
    # AUTOMATIC
    # --------------------------------------------------------

    if config.mode == TradingMode.AUTOMATIC:

        if not config.execution_enabled:

            logger.warning(
                "AUTOMATIC mode requested, but "
                "execution is disabled."
            )

            return {
                "action": "READY_FOR_EXECUTION",
                "mode": "AUTOMATIC",
                "execution_enabled": False,
                "reason": (
                    "Automatic mode selected, "
                    "but broker execution is "
                    "disabled during development."
                ),
            }

        return {
            "action": "READY_FOR_EXECUTION",
            "mode": "AUTOMATIC",
            "execution_enabled": True,
            "reason": (
                "Validated signal is ready "
                "for the execution adapter."
            ),
        }

    return {
        "action": "REJECT",
        "mode": "UNKNOWN",
        "reason": "Unknown trading mode.",
    }


# ============================================================
# DISPLAY
# ============================================================

def describe_mode() -> str:

    config = get_mode_config()

    return (
        f"Mode={config.mode.value} | "
        f"execution_enabled="
        f"{config.execution_enabled} | "
        f"{config.description}"
    )


if __name__ == "__main__":

    print(
        describe_mode()
    )