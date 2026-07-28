"""
Trade models for TrendGuard AI.
"""

from dataclasses import dataclass, field
from datetime import datetime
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

    opened_at: datetime = field(default_factory=datetime.utcnow)
    closed_at: Optional[datetime] = None

    profit: float = 0.0
    ticket: Optional[str] = None

    mode: str = "SIGNAL"

    def approve(self):
        self.status = "APPROVED"

    def execute(self):
        self.status = "EXECUTED"

    def reject(self, reason):
        self.status = "REJECTED"
        self.reason = reason

    def close(self, profit):
        self.status = "CLOSED"
        self.profit = profit
        self.closed_at = datetime.utcnow()

    def __str__(self):
        return (
            f"{self.direction} {self.symbol} | "
            f"Entry: {self.entry} | "
            f"SL: {self.stop_loss} | "
            f"TP: {self.take_profit} | "
            f"Lot: {self.lot_size} | "
            f"Status: {self.status}"
        )