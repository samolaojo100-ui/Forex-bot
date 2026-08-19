"""
Trade Simulator for TrendGuard AI.

Simulates trade opening and closing before a real broker
execution adapter is enabled.

IMPORTANT:

This module does NOT communicate with MT5.

It does NOT call order_send().
"""

from __future__ import annotations

import uuid


DEFAULT_FOREX_CONTRACT_SIZE = 100000.0


class TradeSimulator:
    """
    Simulates opening and closing trades.
    """

    def __init__(
        self,
        contract_size: float = DEFAULT_FOREX_CONTRACT_SIZE,
    ):

        self.contract_size = float(
            contract_size
        )

        if self.contract_size <= 0:

            self.contract_size = (
                DEFAULT_FOREX_CONTRACT_SIZE
            )

    # ========================================================
    # OPEN
    # ========================================================

    def open_trade(
        self,
        trade,
    ):
        """
        Simulate opening a trade.

        No broker communication occurs.
        """

        if trade is None:

            raise ValueError(
                "Cannot open a None trade."
            )

        ticket = (
            f"SIM-"
            f"{uuid.uuid4().hex[:8].upper()}"
        )

        trade.execute(
            ticket
        )

        return trade

    # ========================================================
    # CLOSE
    # ========================================================

    def close_trade(
        self,
        trade,
        exit_price: float,
    ):
        """
        Simulate closing a trade.

        Profit is an approximation based on the configured
        contract size.

        Real MT5 execution should use broker-calculated
        profit rather than this simulator.
        """

        if trade is None:

            raise ValueError(
                "Cannot close a None trade."
            )

        exit_price = float(
            exit_price
        )

        if exit_price <= 0:

            raise ValueError(
                "Exit price must be positive."
            )

        entry_price = float(
            getattr(
                trade,
                "entry_price",
                None,
            )
            or getattr(
                trade,
                "entry",
                0.0,
            )
            or 0.0
        )

        if entry_price <= 0:

            raise ValueError(
                "Trade has no valid entry price."
            )

        lot_size = float(
            getattr(
                trade,
                "lot_size",
                0.0,
            )
            or 0.0
        )

        if lot_size <= 0:

            raise ValueError(
                "Trade has no valid lot size."
            )

        direction = str(
            getattr(
                trade,
                "direction",
                "",
            )
            or ""
        ).upper()

        if direction == "BUY":

            price_movement = (
                exit_price
                -
                entry_price
            )

        elif direction == "SELL":

            price_movement = (
                entry_price
                -
                exit_price
            )

        else:

            raise ValueError(
                "Invalid trade direction."
            )

        profit = (
            price_movement
            *
            self.contract_size
            *
            lot_size
        )

        trade.close(
            exit_price=exit_price,
            profit=profit,
        )

        return trade