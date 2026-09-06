"""
Trade Validator for TrendGuard AI.

Validates a Trade object before it reaches an execution
adapter.

IMPORTANT:
This validator performs structural validation only.
It does not connect to MT5.
It does not call order_check().
It does not call order_send().
"""

from __future__ import annotations

from typing import Tuple


MIN_QUALIFIED_CONFIDENCE = 75.0


class TradeValidator:
    """
    Validate the structural integrity of a Trade object.
    """

    def validate(
        self,
        trade,
    ) -> Tuple[bool, str]:
        """
        Return:

            (True, "Approved")

        when the trade passes structural validation.

        Otherwise return:

            (False, reason)
        """

        # ====================================================
        # BASIC OBJECT VALIDATION
        # ====================================================

        if trade is None:
            return False, "Trade is missing."

        # ====================================================
        # DIRECTION
        # ====================================================

        direction = str(
            getattr(
                trade,
                "direction",
                "",
            )
        ).strip().upper()

        if direction not in (
            "BUY",
            "SELL",
        ):
            return False, "Invalid trade direction."

        # ====================================================
        # CONFIDENCE
        # ====================================================

        try:
            confidence = float(
                getattr(
                    trade,
                    "confidence",
                    0,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return False, "Invalid confidence value."

        if confidence < MIN_QUALIFIED_CONFIDENCE:
            return False, (
                "Confidence below qualified threshold: "
                f"{confidence:.1f}% < "
                f"{MIN_QUALIFIED_CONFIDENCE:.1f}%."
            )

        # ====================================================
        # ENTRY
        # ====================================================

        try:
            entry = float(
                getattr(
                    trade,
                    "entry",
                    0,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return False, "Invalid entry price."

        if entry <= 0:
            return False, "Invalid entry price."

        # ====================================================
        # STOP LOSS
        # ====================================================

        try:
            stop_loss = float(
                getattr(
                    trade,
                    "stop_loss",
                    0,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return False, "Invalid Stop Loss."

        if stop_loss <= 0:
            return False, "Invalid Stop Loss."

        # ====================================================
        # TAKE PROFIT
        # ====================================================

        try:
            take_profit = float(
                getattr(
                    trade,
                    "take_profit",
                    0,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return False, "Invalid Take Profit."

        if take_profit <= 0:
            return False, "Invalid Take Profit."

        # ====================================================
        # PRICE STRUCTURE
        # ====================================================

        if direction == "BUY":

            if not (
                stop_loss < entry < take_profit
            ):
                return False, (
                    "Invalid BUY price structure: "
                    "expected Stop Loss < Entry < Take Profit."
                )

        else:

            if not (
                take_profit < entry < stop_loss
            ):
                return False, (
                    "Invalid SELL price structure: "
                    "expected Take Profit < Entry < Stop Loss."
                )

        # ====================================================
        # LOT SIZE
        # ====================================================

        try:
            lot_size = float(
                getattr(
                    trade,
                    "lot_size",
                    0,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return False, "Invalid lot size."

        if lot_size <= 0:
            return False, "Invalid lot size."

        # ====================================================
        # RISK PERCENT
        # ====================================================

        try:
            risk_percent = float(
                getattr(
                    trade,
                    "risk_percent",
                    0,
                )
            )
        except (
            TypeError,
            ValueError,
        ):
            return False, "Invalid risk percentage."

        if risk_percent <= 0:
            return False, "Risk percentage must be greater than 0."

        # ====================================================
        # SYMBOL
        # ====================================================

        symbol = str(
            getattr(
                trade,
                "symbol",
                "",
            )
        ).strip()

        if not symbol:
            return False, "Trade symbol is missing."

        # ====================================================
        # APPROVED
        # ====================================================

        return True, "Approved"