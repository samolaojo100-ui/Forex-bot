"""
Trading Engine for TrendGuard AI.

Coordinates:

    Signal Engine
        ↓
    Risk Protection
        ↓
    Trade Executor
        ↓
    Portfolio

IMPORTANT:

This legacy execution engine is still simulation-oriented.

The production MT5 validation path is handled separately by
qualified_gate.py + risk_engine.py + broker_adapter.py.

No order_send() is called here.
"""

from __future__ import annotations


class TradingEngine:

    def __init__(
        self,
        signal_engine,
        risk_manager,
        executor,
        portfolio_manager,
        profile,
        account,
    ):

        self.signal_engine = (
            signal_engine
        )

        # ----------------------------------------------------
        # Kept for backwards compatibility with the existing
        # execution tests.
        #
        # The production qualified pipeline uses risk_engine.py
        # instead.
        # ----------------------------------------------------

        self.risk_manager = (
            risk_manager
        )

        self.executor = (
            executor
        )

        self.portfolio_manager = (
            portfolio_manager
        )

        self.profile = (
            profile
        )

        self.account = (
            account
        )

        # ----------------------------------------------------
        # Ensure the executor uses the same portfolio object
        # as the engine.
        # ----------------------------------------------------

        if hasattr(
            self.executor,
            "portfolio",
        ):

            self.executor.portfolio = (
                self.portfolio_manager
            )

    # ========================================================
    # PROCESS MARKET
    # ========================================================

    def process_market(
        self,
        market_data,
    ):
        """
        Generate a signal and process the resulting trade.
        """

        if not isinstance(
            market_data,
            dict,
        ):

            return None

        # ----------------------------------------------------
        # Required market fields.
        # ----------------------------------------------------

        symbol = market_data.get(
            "symbol"
        )

        price = market_data.get(
            "price"
        )

        ema_fast = market_data.get(
            "ema_fast"
        )

        ema_slow = market_data.get(
            "ema_slow"
        )

        rsi = market_data.get(
            "rsi"
        )

        if not symbol:

            return None

        # ----------------------------------------------------
        # Generate trading signal.
        # ----------------------------------------------------

        trade = (
            self.signal_engine.generate_signal(
                symbol,
                price,
                ema_fast,
                ema_slow,
                rsi,
            )
        )

        if trade is None:

            return None

        # ----------------------------------------------------
        # Legacy risk-protection check.
        #
        # This remains here because existing tests and the
        # legacy execution engine depend on it.
        # ----------------------------------------------------

        if self.risk_manager is not None:

            allowed, message = (
                self.risk_manager.can_continue_trading()
            )

            if not allowed:

                return message

        # ----------------------------------------------------
        # Execute through executor.
        # ----------------------------------------------------

        executed_trade = (
            self.executor.process_trade(
                trade,
                self.profile,
                self.account,
            )
        )

        # ----------------------------------------------------
        # IMPORTANT:
        #
        # Do not add the trade again here if the executor
        # already added it to the same PortfolioManager.
        # ----------------------------------------------------

        return executed_trade