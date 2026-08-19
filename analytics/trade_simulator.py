"""
Trade Simulator for TrendGuard AI backtesting.

Simulates one active trade at a time.

Forex P/L model:

    EUR/USD:
        1 standard lot = approximately $10 per pip.

    Therefore:

        profit =
            price_difference
            / pip_size
            * pip_value_per_lot
            * lot_size

This is intentionally a simplified backtest model.
It does not include spread, commission, swap, or slippage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class SimulatedTrade:

    symbol: str
    direction: str

    entry: float
    stop_loss: float
    take_profit: float

    lot_size: float = 1.0

    open_index: int = 0
    close_index: Optional[int] = None

    open_time: Optional[str] = None
    close_time: Optional[str] = None

    exit_price: Optional[float] = None

    profit: float = 0.0

    status: str = "OPEN"

    # Amount originally at risk.
    risk_amount: float = 0.0


class TradeSimulator:

    def __init__(
        self,
        pip_value_per_lot: float = 10.0,
    ):

        self.active_trade: Optional[
            SimulatedTrade
        ] = None

        self.completed_trades = []

        self.pip_value_per_lot = float(
            pip_value_per_lot
        )

    # ==========================================================
    # HELPERS
    # ==========================================================

    @staticmethod
    def pip_size(symbol: str) -> float:

        normalized = (
            symbol
            .upper()
            .replace("/", "")
        )

        if "JPY" in normalized:

            return 0.01

        return 0.0001

    # ==========================================================
    # OPEN TRADE
    # ==========================================================

    def open_trade(
        self,
        symbol,
        direction,
        entry,
        stop_loss,
        take_profit,
        candle_index,
        candle_time,
        lot_size=1.0,
    ):

        if self.active_trade is not None:
            return None

        direction = str(
            direction
        ).upper()

        if direction not in {
            "BUY",
            "SELL",
        }:

            return None

        entry = float(entry)
        stop_loss = float(stop_loss)
        take_profit = float(take_profit)
        lot_size = float(lot_size)

        if (
            entry <= 0
            or stop_loss <= 0
            or take_profit <= 0
            or lot_size <= 0
        ):

            return None

        trade = SimulatedTrade(

            symbol=symbol,

            direction=direction,

            entry=entry,

            stop_loss=stop_loss,

            take_profit=take_profit,

            lot_size=lot_size,

            open_index=int(
                candle_index
            ),

            open_time=str(
                candle_time
            ),
        )

        pip_size = self.pip_size(
            symbol
        )

        stop_distance = abs(
            entry - stop_loss
        )

        stop_pips = (
            stop_distance
            /
            pip_size
        )

        trade.risk_amount = (
            stop_pips
            *
            self.pip_value_per_lot
            *
            lot_size
        )

        self.active_trade = trade

        return trade

    # ==========================================================
    # UPDATE
    # ==========================================================

    def update_trade(
        self,
        high,
        low,
        candle_index,
        candle_time,
    ):

        trade = self.active_trade

        if trade is None:
            return None

        high = float(high)
        low = float(low)

        # ------------------------------------------------------
        # BUY
        # ------------------------------------------------------

        if trade.direction == "BUY":

            hit_stop = (
                low
                <=
                trade.stop_loss
            )

            hit_target = (
                high
                >=
                trade.take_profit
            )

            # Conservative assumption:
            # if both SL and TP occur inside the
            # same candle, assume SL happened first.
            if hit_stop:

                return self.close_trade(
                    price=trade.stop_loss,
                    candle_index=candle_index,
                    candle_time=candle_time,
                    reason="STOP_LOSS",
                )

            if hit_target:

                return self.close_trade(
                    price=trade.take_profit,
                    candle_index=candle_index,
                    candle_time=candle_time,
                    reason="TAKE_PROFIT",
                )

        # ------------------------------------------------------
        # SELL
        # ------------------------------------------------------

        elif trade.direction == "SELL":

            hit_stop = (
                high
                >=
                trade.stop_loss
            )

            hit_target = (
                low
                <=
                trade.take_profit
            )

            # Conservative same-candle handling.
            if hit_stop:

                return self.close_trade(
                    price=trade.stop_loss,
                    candle_index=candle_index,
                    candle_time=candle_time,
                    reason="STOP_LOSS",
                )

            if hit_target:

                return self.close_trade(
                    price=trade.take_profit,
                    candle_index=candle_index,
                    candle_time=candle_time,
                    reason="TAKE_PROFIT",
                )

        return None

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close_trade(
        self,
        price,
        candle_index,
        candle_time,
        reason="MANUAL",
    ):

        trade = self.active_trade

        if trade is None:
            return None

        price = float(price)

        trade.exit_price = price

        trade.close_index = int(
            candle_index
        )

        trade.close_time = str(
            candle_time
        )

        trade.status = str(
            reason
        )

        pip_size = self.pip_size(
            trade.symbol
        )

        if trade.direction == "BUY":

            price_difference = (
                trade.exit_price
                -
                trade.entry
            )

        else:

            price_difference = (
                trade.entry
                -
                trade.exit_price
            )

        pips = (
            price_difference
            /
            pip_size
        )

        trade.profit = (
            pips
            *
            self.pip_value_per_lot
            *
            trade.lot_size
        )

        trade.profit = round(
            trade.profit,
            2,
        )

        self.completed_trades.append(
            trade
        )

        self.active_trade = None

        return trade

    # ==========================================================
    # STATUS
    # ==========================================================

    def has_open_trade(self):

        return (
            self.active_trade
            is not None
        )

    def get_active_trade(self):

        return self.active_trade

    def get_completed_trades(self):

        return list(
            self.completed_trades
        )

    # ==========================================================
    # RESET
    # ==========================================================

    def reset(self):

        self.active_trade = None

        self.completed_trades = []