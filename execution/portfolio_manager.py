"""
Portfolio Manager for TrendGuard AI.

Tracks active and closed trades.
"""


class PortfolioManager:

    def __init__(self):

        self.open_trades = []
        self.closed_trades = []


    def add_trade(self, trade):
        """
        Add executed trade to portfolio.
        """

        self.open_trades.append(trade)

        return trade



    def remove_trade(self, ticket):
        """
        Remove trade from open trades.
        """

        for trade in self.open_trades:

            if trade.ticket == ticket:

                self.open_trades.remove(trade)

                return trade

        return None



    def close_trade(self, ticket):
        """
        Move trade from open list to closed list.
        """

        trade = self.remove_trade(ticket)

        if trade:

            trade.status = "CLOSED"

            self.closed_trades.append(trade)

            return trade

        return None



    def get_open_trades(self):
        """
        Return active trades.
        """

        return self.open_trades



    def get_closed_trades(self):
        """
        Return closed trades.
        """

        return self.closed_trades



    def get_open_trade_count(self):
        """
        Count active trades.
        """

        return len(self.open_trades)



    def get_closed_trade_count(self):
        """
        Count closed trades.
        """

        return len(self.closed_trades)



    def trade_exists(self, ticket):
        """
        Check if ticket exists in open trades.
        """

        for trade in self.open_trades:

            if trade.ticket == ticket:

                return True

        return False



    def get_all_trades(self):
        """
        Return all trades.
        """

        return (
            self.open_trades +
            self.closed_trades
        )