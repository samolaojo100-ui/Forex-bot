"""
Trade Executor for TrendGuard AI.

Controls the complete trade execution workflow.
"""

from execution.trade_history import TradeHistory
from execution.validator import TradeValidator
from execution.simulator import TradeSimulator
from execution.execution_manager import ExecutionManager
from execution.trade_models import Trade


class TradeExecutor:

    def __init__(self):

        self.validator = TradeValidator()
        self.simulator = TradeSimulator()
        self.manager = None
        self.history = TradeHistory()


    def process_trade(self, trade: Trade, profile, account):

        # Create execution manager using user profile and account
        self.manager = ExecutionManager(
            profile,
            account
        )


        # Step 1: Execution Manager check
        allowed, reason = self.manager.can_execute(trade)

        if not allowed:
            trade.reject(reason)
            return trade


        # Step 2: Validate trade
        approved, reason = self.validator.validate(trade)

        if not approved:
            trade.reject(reason)
            return trade


        # Step 3: Execute trade
        executed_trade = self.simulator.open_trade(trade)


        # Step 4: Save trade history
        self.history.add_trade(executed_trade)


        # Step 5: Record successful trade
        self.manager.record_trade()


        return executed_trade