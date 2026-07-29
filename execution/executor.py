"""
Trade Executor for TrendGuard AI.

Controls the complete trade execution workflow.
"""

from execution.validator import TradeValidator
from execution.simulator import TradeSimulator
from execution.execution_manager import ExecutionManager
from execution.trade_models import Trade
from execution.portfolio_manager import PortfolioManager
from execution.trade_history import TradeHistory


class TradeExecutor:

    def __init__(self):

        self.validator = TradeValidator()
        self.simulator = TradeSimulator()
        self.manager = None

        # Track active trades
        self.portfolio = PortfolioManager()

        # Store trade history
        self.history = TradeHistory()

    def process_trade(self, trade: Trade, profile, account):
        """
        Validate and execute a trade.
        """

        # Create execution manager
        self.manager = ExecutionManager(profile, account)

        # Step 1: Risk check
        allowed, reason = self.manager.can_execute(trade)

        if not allowed:
            trade.reject(reason)
            return trade

        # Step 2: Validation
        approved, reason = self.validator.validate(trade)

        if not approved:
            trade.reject(reason)
            return trade

        # Step 3: Execute trade
        executed_trade = self.simulator.open_trade(trade)

        # Step 4: Add to portfolio
        self.portfolio.add_trade(executed_trade)

        # Step 5: Save to history
        self.history.add_trade(executed_trade)

        # Step 6: Update execution statistics
        self.manager.record_trade()

        return executed_trade

    def close_trade(self, trade: Trade, exit_price: float, account):
        """
        Close an existing trade.
        """

        # Simulate closing the trade
        closed_trade = self.simulator.close_trade(
            trade,
            exit_price
        )

        # Update account balance
        account.update_balance(
            account.balance + closed_trade.profit
        )

        # Remove from portfolio
        self.portfolio.close_trade(
            closed_trade.ticket
        )

        # Save closed trade
        self.history.add_trade(
            closed_trade
        )

        return closed_trade