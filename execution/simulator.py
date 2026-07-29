"""
Trade Simulator for TrendGuard AI.

Simulates trade execution before connecting to MetaTrader 5.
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

        ticket = f"SIM-{uuid.uuid4().hex[:8]}"

        trade.execute(ticket)

        return trade

    def close_trade(self, trade, exit_price):
        """
        Simulate closing a trade and calculate profit.
        """

        trade.exit_price = exit_price

        # Calculate price movement
        if trade.direction.upper() == "BUY":
            points = exit_price - trade.entry_price
        else:
            points = trade.entry_price - exit_price

        # Simple profit calculation
        # (Later we'll replace this with MT5's actual contract-size calculation.)
        profit = points * 100000 * trade.lot_size

        trade.close(exit_price, profit)

        return trade