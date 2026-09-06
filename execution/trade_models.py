"""
Trade Models for TrendGuard AI.

Internal trade state model.

This module does not communicate with MT5.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import (
    datetime,
    timezone,
)
from typing import Optional


@dataclass
class Trade:

    symbol: str
    direction: str

    entry: float
    stop_loss: float
    take_profit: float

    lot_size: float
    risk_percent: float
    confidence: float

    status: str = "PENDING"
    reason: str = ""

    opened_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None

    entry_price: Optional[float] = None
    exit_price: Optional[float] = None

    profit: float = 0.0

    ticket: Optional[str] = None

    mode: str = "AUTO"

    # ========================================================
    # EXECUTE
    # ========================================================

    def execute(
        self,
        ticket: str,
    ):
        """
        Mark the trade as executed.

        This only changes model state.
        It does not communicate with MT5.
        """

        self.ticket = str(
            ticket
        )

        self.status = "EXECUTED"

        self.entry_price = float(
            self.entry
        )

        self.opened_at = (
            datetime.now(
                timezone.utc
            )
        )

        return self

    # ========================================================
    # CLOSE
    # ========================================================

    def close(
        self,
        exit_price: float,
        profit: float,
    ):
        """
        Close the trade and record its result.
        """

        self.exit_price = float(
            exit_price
        )

        self.profit = float(
            profit
        )

        self.closed_at = (
            datetime.now(
                timezone.utc
            )
        )

        self.status = "CLOSED"

        return self

    # ========================================================
    # REJECT
    # ========================================================

    def reject(
        self,
        reason: str,
    ):
        """
        Mark the trade as rejected.
        """

        self.status = "REJECTED"

        self.reason = str(
            reason
        )

        return self

    # ========================================================
    # STATE HELPERS
    # ========================================================

    def is_open(self):

        return (
            self.status
            == "EXECUTED"
        )

    def is_closed(self):

        return (
            self.status
            == "CLOSED"
        )

    def is_rejected(self):

        return (
            self.status
            == "REJECTED"
        )

    def is_pending(self):

        return (
            self.status
            == "PENDING"
        )