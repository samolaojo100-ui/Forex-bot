"""
Trading Engine for TrendGuard AI.

Connects:
Signal Engine
Risk Manager
Trade Executor
Portfolio Manager
"""


class TradingEngine:


    def __init__(
        self,
        signal_engine,
        risk_manager,
        executor,
        portfolio_manager,
        profile,
        account
    ):

        self.signal_engine = signal_engine
        self.risk_manager = risk_manager
        self.executor = executor
        self.portfolio_manager = portfolio_manager

        self.profile = profile
        self.account = account



    def process_market(
        self,
        market_data
    ):

        """
        Generate signal and process trade.
        """


        # Generate trading signal

        trade = self.signal_engine.generate_signal(
            market_data["symbol"],
            market_data["price"],
            market_data["ema_fast"],
            market_data["ema_slow"],
            market_data["rsi"]
        )


        if trade is None:

            return None



        # Risk protection check

        allowed, message = (
            self.risk_manager.can_continue_trading()
        )


        if not allowed:

            return message



        # Execute trade using real executor

        executed_trade = self.executor.process_trade(
            trade,
            self.profile,
            self.account
        )



        # Add executed trade to portfolio

        self.portfolio_manager.add_trade(
            executed_trade
        )


        return executed_trade