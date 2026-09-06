"""
Trade Executor for TrendGuard AI.

Controls the internal trade execution workflow.

IMPORTANT:

This executor currently uses the simulator.

It does NOT call MT5 order_send().
"""

from __future__ import annotations

from execution.validator import TradeValidator
from execution.simulator import TradeSimulator
from execution.execution_manager import ExecutionManager
from execution.trade_models import Trade
from execution.portfolio_manager import PortfolioManager
from execution.trade_history import TradeHistory


class TradeExecutor:

    def __init__(
        self,
        portfolio_manager=None,
        trade_history=None,
        simulator=None,
    ):

        self.validator = (
            TradeValidator()
        )

        self.simulator = (
            simulator
            if simulator is not None
            else TradeSimulator()
        )

        self.manager = None

        # ----------------------------------------------------
        # Shared portfolio.
        #
        # TradingEngine can inject its own PortfolioManager.
        # ----------------------------------------------------

        self.portfolio = (
            portfolio_manager
            if portfolio_manager is not None
            else PortfolioManager()
        )

        # ----------------------------------------------------
        # Shared history.
        # ----------------------------------------------------

        self.history = (
            trade_history
            if trade_history is not None
            else TradeHistory()
        )

    # ========================================================
    # PROCESS TRADE
    # ========================================================

    def process_trade(
        self,
        trade: Trade,
        profile,
        account,
    ):
        """
        Validate and process a trade through the current
        simulation execution pipeline.

        The order is:

            ExecutionManager
                ↓
            Validator
                ↓
            Simulator
                ↓
            Portfolio
                ↓
            History
        """

        if trade is None:

            return None

        # ----------------------------------------------------
        # Create execution manager.
        # ----------------------------------------------------

        self.manager = (
            ExecutionManager(
                profile,
                account,
            )
        )

        # ----------------------------------------------------
        # STEP 1 — RISK / EXECUTION POLICY
        # ----------------------------------------------------

        allowed, reason = (
            self.manager.can_execute(
                trade
            )
        )

        if not allowed:

            trade.reject(
                reason
            )

            return trade

        # ----------------------------------------------------
        # STEP 2 — STRUCTURAL VALIDATION
        # ----------------------------------------------------

        approved, reason = (
            self.validator.validate(
                trade
            )
        )

        if not approved:

            trade.reject(
                reason
            )

            return trade

        # ----------------------------------------------------
        # STEP 3 — SIMULATED EXECUTION
        # ----------------------------------------------------

        executed_trade = (
            self.simulator.open_trade(
                trade
            )
        )

        # ----------------------------------------------------
        # STEP 4 — PORTFOLIO
        # ----------------------------------------------------

        self.portfolio.add_trade(
            executed_trade
        )

        # ----------------------------------------------------
        # STEP 5 — HISTORY
        # ----------------------------------------------------

        self.history.add_trade(
            executed_trade
        )

        # ----------------------------------------------------
        # STEP 6 — STATISTICS
        # ----------------------------------------------------

        self.manager.record_trade()

        return executed_trade

    # ========================================================
    # CLOSE TRADE
    # ========================================================

    def close_trade(
        self,
        trade: Trade,
        exit_price: float,
        account,
    ):
        """
        Close an existing simulated trade.
        """

        if trade is None:

            return None

        # ----------------------------------------------------
        # Simulated close.
        # ----------------------------------------------------

        closed_trade = (
            self.simulator.close_trade(
                trade,
                exit_price,
            )
        )

        # ----------------------------------------------------
        # Update account balance.
        #
        # AccountManager owns the actual balance update logic.
        # ----------------------------------------------------

        current_balance = float(
            getattr(
                account,
                "balance",
                0.0,
            )
            or 0.0
        )

        new_balance = (
            current_balance
            +
            float(
                closed_trade.profit
            )
        )

        account.update_balance(
            new_balance
        )

        # ----------------------------------------------------
        # Portfolio.
        # ----------------------------------------------------

        self.portfolio.close_trade(
            trade=closed_trade
        )

        # ----------------------------------------------------
        # History.
        # ----------------------------------------------------

        self.history.add_trade(
            closed_trade
        )

        return closed_trade