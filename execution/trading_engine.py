"""
Trading Engine for TrendGuard AI.

Connects signal generation,
risk management,
execution,
and portfolio handling.
"""


class TradingEngine:

    def __init__(
        self,
        signal_engine,
        risk_manager,
        executor,
        portfolio_manager
    ):

        self.signal_engine = signal_engine
        self.risk_manager = risk_manager
        self.executor = executor
        self.portfolio_manager = portfolio_manager


    def process_market(self, market_data):

        # Generate trade signal
        trade = self.signal_engine.generate_signal(
            market_data
        )


        if trade is None:
            return None


        # Risk check
        allowed, message = (
            self.risk_manager.can_continue_trading()
        )


        if not allowed:
            return message


        # Execute trade
        executed_trade = self.executor.execute(
            trade
        )


        # Store position
        self.portfolio_manager.add_trade(
            executed_trade
        )


        return executed_trade