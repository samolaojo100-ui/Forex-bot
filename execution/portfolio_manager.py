"""
Portfolio Manager for TrendGuard AI.

Tracks all currently open trades.
"""


class PortfolioManager:

    def __init__(self):

        # List of active trades
        self.open_trades = []

    def add_trade(self, trade):
        """
        Add a newly executed trade to the portfolio.
        """

        self.open_trades.append(trade)

        return trade

    def close_trade(self, ticket):
        """
        Close a trade using its ticket number.
        """

        for trade in self.open_trades:

            if trade.ticket == ticket:

                self.open_trades.remove(trade)

                return trade

        return None

    def get_open_trades(self):
        """
        Return all currently open trades.
        """

        return self.open_trades

    def get_open_trade_count(self):
        """
        Return the number of active trades.
        """

        return len(self.open_trades)

    def trade_exists(self, ticket):
        """
        Check whether a trade exists in the portfolio.
        """

        for trade in self.open_trades:

            if trade.ticket == ticket:
                return True

        return False