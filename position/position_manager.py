"""
Position Manager for TrendGuard AI.

Handles open positions after execution.
"""


class PositionManager:

    def __init__(self):

        self.positions = []

    def add_position(self, trade):
        """
        Add a newly opened position.
        """

        self.positions.append(trade)

        return trade

    def remove_position(self, ticket):
        """
        Remove a position by ticket.
        """

        for trade in self.positions:

            if trade.ticket == ticket:

                self.positions.remove(trade)

                return trade

        return None

    def get_position(self, ticket):
        """
        Find a position by ticket.
        """

        for trade in self.positions:

            if trade.ticket == ticket:
                return trade

        return None

    def get_all_positions(self):
        """
        Return every open position.
        """

        return self.positions

    def get_position_count(self):
        """
        Return number of open positions.
        """

        return len(self.positions)

    def move_to_break_even(self, ticket):
        """
        Move Stop Loss to entry price.
        """

        trade = self.get_position(ticket)

        if trade is None:
            return False

        trade.stop_loss = trade.entry

        return True

    def update_trailing_stop(self, ticket, new_stop):
        """
        Update trailing stop.
        """

        trade = self.get_position(ticket)

        if trade is None:
            return False

        if trade.direction == "BUY":

            if new_stop > trade.stop_loss:
                trade.stop_loss = new_stop

        else:

            if new_stop < trade.stop_loss:
                trade.stop_loss = new_stop

        return True

    def close_position(self, ticket):

        return self.remove_position(ticket)

    def close_all_positions(self):
        """
        Close every open position.
        """

        closed = self.positions.copy()

        self.positions.clear()

        return closed

    def total_profit(self):
        """
        Calculate total floating profit.
        """

        total = 0

        for trade in self.positions:

            total += trade.profit

        return total

    def has_open_positions(self):

        return len(self.positions) > 0