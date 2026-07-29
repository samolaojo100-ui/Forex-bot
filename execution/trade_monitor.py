"""
Trade Monitor for TrendGuard AI.

Monitors open positions and closes
trades when Stop Loss or Take Profit
conditions are reached.
"""


class TradeMonitor:


    def __init__(
        self,
        portfolio_manager,
        executor
    ):

        self.portfolio_manager = portfolio_manager
        self.executor = executor



    def check_positions(
        self,
        current_price,
        account
    ):

        closed_trades = []


        open_trades = (
            self.portfolio_manager.get_open_trades()
        )


        for trade in open_trades.copy():


            # BUY trade checks

            if trade.direction == "BUY":


                # Stop Loss hit

                if current_price <= trade.stop_loss:

                    closed = self.executor.close_trade(
                        trade,
                        current_price,
                        account
                    )

                    closed_trades.append(closed)



                # Take Profit hit

                elif current_price >= trade.take_profit:

                    closed = self.executor.close_trade(
                        trade,
                        current_price,
                        account
                    )

                    closed_trades.append(closed)



            # SELL trade checks

            else:


                if current_price >= trade.stop_loss:

                    closed = self.executor.close_trade(
                        trade,
                        current_price,
                        account
                    )

                    closed_trades.append(closed)



                elif current_price <= trade.take_profit:

                    closed = self.executor.close_trade(
                        trade,
                        current_price,
                        account
                    )

                    closed_trades.append(closed)



        return closed_trades