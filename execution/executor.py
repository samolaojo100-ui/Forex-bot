"""
Trade Executor for TrendGuard AI.

This module controls the trade execution workflow.
"""

from execution.validator import TradeValidator
from execution.simulator import TradeSimulator
from execution.trade_models import Trade


class TradeExecutor:
    """
    Handles the complete trade execution process.
    """

    def __init__(self):
        self.validator = TradeValidator()
        self.simulator = TradeSimulator()

    def process_trade(self, trade: Trade):
        """
        Process a trade request.
        """

        # Step 1: Validate
        approved, reason = self.validator.validate(trade)

        if not approved:
            trade.reject(reason)
            return trade

        # Step 2: Simulate execution
        executed_trade = self.simulator.open_trade(trade)

        return executed_trade