"""
Portfolio Manager for TrendGuard AI.

Tracks active and closed trades.

This module is responsible only for portfolio state.
It does not calculate risk and does not communicate with MT5.
"""

from __future__ import annotations

from typing import Optional


class PortfolioManager:
    """
    Tracks currently open and historically closed trades.
    """

    def __init__(self):

        self.open_trades: list = []

        self.closed_trades: list = []

    # ========================================================
    # ADD TRADE
    # ========================================================

    def add_trade(self, trade):
        """
        Add a trade to the active portfolio.

        Returns the same trade object.
        """

        if trade is None:
            return None

        # Avoid duplicate active trades.
        ticket = getattr(
            trade,
            "ticket",
            None,
        )

        if ticket is not None:

            if self.trade_exists(ticket):

                return trade

        self.open_trades.append(
            trade
        )

        return trade

    # ========================================================
    # REMOVE TRADE
    # ========================================================

    def remove_trade(
        self,
        ticket,
    ):
        """
        Remove an active trade by ticket.

        Returns the removed trade or None.
        """

        if ticket is None:
            return None

        for index, trade in enumerate(
            list(self.open_trades)
        ):

            if getattr(
                trade,
                "ticket",
                None,
            ) == ticket:

                return self.open_trades.pop(
                    index
                )

        return None

    # ========================================================
    # CLOSE TRADE
    # ========================================================

    def close_trade(
        self,
        ticket=None,
        trade=None,
    ):
        """
        Move an active trade into closed trades.

        Either `ticket` or `trade` may be supplied.

        Returns the closed trade or None.
        """

        target = None

        # ----------------------------------------------------
        # Direct trade reference
        # ----------------------------------------------------

        if trade is not None:

            target = trade

            ticket = getattr(
                trade,
                "ticket",
                None,
            )

            if ticket is not None:

                target = self.remove_trade(
                    ticket
                )

            else:

                # Remove by object identity.
                for index, active in enumerate(
                    list(self.open_trades)
                ):

                    if active is trade:

                        target = (
                            self.open_trades.pop(
                                index
                            )
                        )

                        break

        # ----------------------------------------------------
        # Ticket lookup
        # ----------------------------------------------------

        elif ticket is not None:

            target = self.remove_trade(
                ticket
            )

        if target is None:

            return None

        target.status = "CLOSED"

        # Prevent duplicate closed entries.
        if target not in self.closed_trades:

            self.closed_trades.append(
                target
            )

        return target

    # ========================================================
    # OPEN TRADES
    # ========================================================

    def get_open_trades(self):
        """
        Return a copy of active trades.
        """

        return list(
            self.open_trades
        )

    # ========================================================
    # CLOSED TRADES
    # ========================================================

    def get_closed_trades(self):
        """
        Return a copy of closed trades.
        """

        return list(
            self.closed_trades
        )

    # ========================================================
    # ALL TRADES
    # ========================================================

    def get_all_trades(self):
        """
        Return all active and closed trades.
        """

        return (
            list(self.open_trades)
            +
            list(self.closed_trades)
        )

    # ========================================================
    # COUNTS
    # ========================================================

    def get_open_trade_count(self):

        return len(
            self.open_trades
        )

    def get_closed_trade_count(self):

        return len(
            self.closed_trades
        )

    def get_total_trade_count(self):

        return (
            len(self.open_trades)
            +
            len(self.closed_trades)
        )

    # ========================================================
    # EXISTENCE
    # ========================================================

    def trade_exists(
        self,
        ticket,
    ):

        if ticket is None:
            return False

        for trade in self.open_trades:

            if getattr(
                trade,
                "ticket",
                None,
            ) == ticket:

                return True

        return False

    # ========================================================
    # CLEAR
    # ========================================================

    def clear(self):
        """
        Clear portfolio state.

        Primarily useful for tests/simulation resets.
        """

        self.open_trades.clear()

        self.closed_trades.clear()