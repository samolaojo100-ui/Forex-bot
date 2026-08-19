"""
Trade Validator for TrendGuard AI.

Validates a Trade object before it reaches an execution
adapter.

IMPORTANT:
This validator does not send orders to MT5.
"""

from typing import Tuple


class TradeValidator:
    """
    Validates whether a trade is structurally valid.
    """

    def validate(
        self,
        trade,
    ) -> Tuple[bool, str]:
        """
        Returns:

            (True, "Approved")

        or:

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
        ).upper()

        if direction not in (
            "BUY",
            "SELL",
        ):

            return False, (
                "Invalid trade direction."
            )

        # ====================================================
        # CONFIDENCE
        # ====================================================

        confidence = float(
            getattr(
                trade,
                "confidence",
                0,
            )
        )

        if confidence < 70:
            return False, (
                "Confidence too low."
            )

        # ====================================================
        # ENTRY
        # ====================================================

        entry = float(
            getattr(
                trade,
                "entry",
                0,
            )
        )

        if entry <= 0:
            return False, (
                "Invalid entry price."
            )

        # ====================================================
        # STOP LOSS
        # ====================================================

        stop_loss = float(
            getattr(
                trade,
                "stop_loss",
                0,
            )
        )

        if stop_loss <= 0:
            return False, (
                "Invalid Stop Loss."
            )

        # ====================================================
        # TAKE PROFIT
        # ====================================================

        take_profit = float(
            getattr(
                trade,
                "take_profit",
                0,
            )
        )

        if take_profit <= 0:
            return False, (
                "Invalid Take Profit."
            )

        # ====================================================
        # PRICE STRUCTURE
        # ====================================================

        if direction == "BUY":

            if not (
                stop_loss < entry
                < take_profit
            ):

                return False, (
                    "Invalid BUY price structure: "
                    "expected Stop Loss < Entry < Take Profit."
                )

        elif direction == "SELL":

            if not (
                take_profit
                < entry
                < stop_loss
            ):

                return False, (
                    "Invalid SELL price structure: "
                    "expected Take Profit < Entry < Stop Loss."
                )

        # ====================================================
        # LOT SIZE
        # ====================================================

        lot_size = float(
            getattr(
                trade,
                "lot_size",
                0,
            )
        )

        if lot_size <= 0:
            return False, (
                "Invalid lot size."
            )

        # ====================================================
        # RISK PERCENT
        # ====================================================

        risk_percent = float(
            getattr(
                trade,
                "risk_percent",
                0,
            )
        )

        if risk_percent <= 0:
            return False, (
                "Invalid risk percentage."
            )

        # ====================================================
        # APPROVED
        # ====================================================

        return True, "Approved"