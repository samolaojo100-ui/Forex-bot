"""
Trade Models for TrendGuard AI.
"""

from dataclasses import dataclass
from datetime import datetime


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

    opened_at: datetime | None = None
    closed_at: datetime | None = None

    entry_price: float | None = None
    exit_price: float | None = None

    profit: float = 0.0
    ticket: str | None = None

    mode: str = "AUTO"

    def execute(self, ticket: str):
        """
        Mark trade as executed.
        """
        self.ticket = ticket
        self.status = "EXECUTED"
        self.entry_price = self.entry
        self.opened_at = datetime.utcnow()

    def close(self, exit_price: float, profit: float):
        """
        Close the trade.
        """
        self.exit_price = exit_price
        self.profit = profit
        self.closed_at = datetime.utcnow()
        self.status = "CLOSED"

    def reject(self, reason: str):
        """
        Reject the trade.
        """
        self.status = "REJECTED"
        self.reason = reason

    def is_open(self):
        return self.status == "EXECUTED"

    def is_closed(self):
        return self.status == "CLOSED"