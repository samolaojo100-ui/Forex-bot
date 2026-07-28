"""
Trade Validator for TrendGuard AI.

This module validates whether a signal is allowed
to proceed to execution.
"""

from typing import Tuple


class TradeValidator:
    """
    Validates a trade before execution.
    """

    def validate(self, trade) -> Tuple[bool, str]:
        """
        Returns:
            (True, "Approved") if valid
            (False, reason) if rejected
        """

        # Basic validation

        if trade.confidence < 70:
            return False, "Confidence too low."

        if trade.entry <= 0:
            return False, "Invalid entry price."

        if trade.stop_loss <= 0:
            return False, "Invalid Stop Loss."

        if trade.take_profit <= 0:
            return False, "Invalid Take Profit."

        if trade.lot_size <= 0:
            return False, "Invalid lot size."

        return True, "Approved"