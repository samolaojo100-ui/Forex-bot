"""
Trade Simulator for TrendGuard AI.

This module simulates trade execution
before connecting to MT5.
"""

import uuid
from datetime import datetime


class TradeSimulator:
    """
    Simulates opening and closing trades.
    """

    def open_trade(self, trade):
        """
        Simulate opening a trade.
        """

        trade.ticket = f"SIM-{uuid.uuid4().hex[:8]}"
        trade.status = "EXECUTED"
        trade.opened_at = datetime.utcnow()

        return trade

    def close_trade(self, trade, profit):
        """
        Simulate closing a trade.
        """

        trade.status = "CLOSED"
        trade.profit = profit
        trade.closed_at = datetime.utcnow()

        return trade