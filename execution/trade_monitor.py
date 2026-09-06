"""
Trade Monitor for TrendGuard AI.

Checks open trades and automatically closes
positions when stop loss or take profit is reached.
"""

from datetime import datetime


class TradeMonitor:


    def __init__(self, portfolio, executor=None):

        self.portfolio = portfolio
        self.executor = executor



    def check_positions(self, current_price, account=None):

        closed_trades = []


        open_trades = list(
            self.portfolio.get_open_trades()
        )


        for trade in open_trades:


            should_close = False
            reason = ""


            # BUY trade
            if trade.direction == "BUY":


                if current_price >= trade.take_profit:

                    should_close = True
                    reason = "EMA confirmation"


                elif current_price <= trade.stop_loss:

                    should_close = True
                    reason = "Stop loss hit"



            # SELL trade
            elif trade.direction == "SELL":


                if current_price <= trade.take_profit:

                    should_close = True
                    reason = "Take profit hit"


                elif current_price >= trade.stop_loss:

                    should_close = True
                    reason = "Stop loss hit"



            if should_close:


                # Use executor if available
                if self.executor is not None:


                    closed_trade = self.executor.close_trade(
                        trade,
                        current_price,
                        account
                    )


                else:


                    closed_trade = trade

                    closed_trade.status = "CLOSED"

                    closed_trade.exit_price = current_price

                    closed_trade.closed_at = datetime.now()


                    if trade.direction == "BUY":

                        closed_trade.profit = (
                            current_price - trade.entry
                        )


                    else:

                        closed_trade.profit = (
                            trade.entry - current_price
                        )


                    self.portfolio.close_trade(
                        trade.ticket
                    )


                closed_trade.reason = reason


                closed_trades.append(
                    closed_trade
                )


        return closed_trades