from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import pandas as pd

from analytics.trade_simulator import TradeSimulator
from signals import generate_signal


@dataclass
class BacktestConfig:
    """
    Configuration for the historical backtester.
    """

    risk_percent: float = 1.0
    max_drawdown_percent: float = 10.0


class Backtester:
    """
    Historical backtesting engine for TrendGuard AI.

    Workflow:

        Historical candle
              ↓
        generate_signal()
              ↓
        validate signal
              ↓
        open simulated trade
              ↓
        monitor SL / TP
              ↓
        close simulated trade
              ↓
        calculate performance

    Important:

        - This is simulation only.
        - It never sends an MT5 order.
        - Only one trade is allowed at a time.
        - No real money is involved.
    """

    def __init__(
        self,
        initial_balance: float = 10_000.0,
        lot_size: Optional[float] = None,
        risk_percent: float = 1.0,
        max_drawdown_percent: float = 10.0,
    ):
        self.initial_balance = float(initial_balance)
        self.balance = float(initial_balance)

        self.config = BacktestConfig(
            risk_percent=float(risk_percent),
            max_drawdown_percent=float(
                max_drawdown_percent
            ),
        )

        # If a fixed lot size is supplied, use it.
        # Otherwise calculate position size from risk.
        self.lot_size = (
            float(lot_size)
            if lot_size is not None
            else None
        )

        self.simulator = TradeSimulator()

        self.trade_history = []

    # ==========================================================
    # RESET
    # ==========================================================

    def reset(self) -> None:
        """Reset the backtester to its initial state."""

        self.balance = self.initial_balance

        self.trade_history.clear()

        self.simulator.reset()

    # ==========================================================
    # RISK / POSITION SIZING
    # ==========================================================

    def calculate_lot_size(
        self,
        stop_loss_pips: float,
    ) -> float:
        """
        Calculate lot size from account risk.

        Formula:

            risk_amount =
                balance × risk_percent / 100

            lot_size =
                risk_amount
                /
                (stop_loss_pips × $10)

        Assumption:

            1 standard lot ≈ $10 per pip

        Example:

            Balance = $10,000
            Risk = 1%
            SL = 20 pips

            Risk amount = $100

            Lot size =
                100 / (20 × 10)
                = 0.50 lots
        """

        try:
            stop_loss_pips = float(
                stop_loss_pips
            )
        except (TypeError, ValueError):
            return 0.0

        if stop_loss_pips <= 0:
            return 0.0

        risk_amount = (
            self.balance
            * self.config.risk_percent
            / 100.0
        )

        pip_value_per_lot = 10.0

        lot_size = (
            risk_amount
            /
            (
                stop_loss_pips
                * pip_value_per_lot
            )
        )

        return round(
            max(lot_size, 0.0),
            2,
        )

    # ==========================================================
    # SIGNAL HELPERS
    # ==========================================================

    @staticmethod
    def _signal_direction(
        signal,
    ) -> Optional[str]:
        """
        Safely extract a signal direction.

        Supports:

            BUY
            SELL
        """

        if signal is None:
            return None

        direction = getattr(
            signal,
            "direction",
            None,
        )

        if direction is None:
            return None

        direction = str(
            direction
        ).upper().strip()

        if direction not in {
            "BUY",
            "SELL",
        }:
            return None

        return direction

    @staticmethod
    def _get_signal_price(
        signal,
        primary_name: str,
        *fallback_names: str,
    ):
        """
        Read a signal price while supporting
        alternative attribute names.

        Example:

            stop_loss
            sl

        or:

            take_profit
            tp1
        """

        names = (
            primary_name,
            *fallback_names,
        )

        for name in names:

            value = getattr(
                signal,
                name,
                None,
            )

            if value is not None:
                return value

        return None

    @classmethod
    def _signal_is_tradeable(
        cls,
        signal,
    ) -> bool:
        """
        Determine whether a signal is valid
        and allowed to become a simulated trade.
        """

        if signal is None:
            return False

        # Explicit no-trade gate.
        if getattr(
            signal,
            "no_trade",
            False,
        ):
            return False

        # News-blocked signals must not trade.
        if getattr(
            signal,
            "news_blocked",
            False,
        ):
            return False

        direction = cls._signal_direction(
            signal
        )

        if direction is None:
            return False

        entry = cls._get_signal_price(
            signal,
            "entry",
        )

        stop_loss = cls._get_signal_price(
            signal,
            "stop_loss",
            "sl",
        )

        take_profit = cls._get_signal_price(
            signal,
            "take_profit",
            "tp1",
        )

        if (
            entry is None
            or stop_loss is None
            or take_profit is None
        ):
            return False

        try:

            entry = float(entry)
            stop_loss = float(stop_loss)
            take_profit = float(
                take_profit
            )

        except (
            TypeError,
            ValueError,
        ):

            return False

        if (
            entry <= 0
            or stop_loss <= 0
            or take_profit <= 0
        ):
            return False

        # Directional validation.
        if direction == "BUY":

            if stop_loss >= entry:
                return False

            if take_profit <= entry:
                return False

        elif direction == "SELL":

            if stop_loss <= entry:
                return False

            if take_profit >= entry:
                return False

        return True

    # ==========================================================
    # PUBLIC TRADE VALIDATION
    # ==========================================================

    @classmethod
    def can_trade(
        cls,
        signal,
    ):
        """
        Validate a signal before opening a trade.

        Returns:

            (True, "OK")

        or:

            (False, "REASON")
        """

        if signal is None:
            return (
                False,
                "NO_SIGNAL",
            )

        if getattr(
            signal,
            "no_trade",
            False,
        ):
            return (
                False,
                "NO_TRADE",
            )

        if getattr(
            signal,
            "news_blocked",
            False,
        ):
            return (
                False,
                "NEWS_BLOCKED",
            )

        direction = cls._signal_direction(
            signal
        )

        if direction is None:
            return (
                False,
                "INVALID_DIRECTION",
            )

        entry = cls._get_signal_price(
            signal,
            "entry",
        )

        stop_loss = cls._get_signal_price(
            signal,
            "stop_loss",
            "sl",
        )

        take_profit = cls._get_signal_price(
            signal,
            "take_profit",
            "tp1",
        )

        if entry is None:
            return (
                False,
                "MISSING_ENTRY",
            )

        if stop_loss is None:
            return (
                False,
                "MISSING_STOP_LOSS",
            )

        if take_profit is None:
            return (
                False,
                "MISSING_TAKE_PROFIT",
            )

        try:

            entry = float(entry)
            stop_loss = float(stop_loss)
            take_profit = float(
                take_profit
            )

        except (
            TypeError,
            ValueError,
        ):

            return (
                False,
                "INVALID_PRICE",
            )

        if entry <= 0:
            return (
                False,
                "INVALID_ENTRY",
            )

        if stop_loss <= 0:
            return (
                False,
                "INVALID_STOP_LOSS",
            )

        if take_profit <= 0:
            return (
                False,
                "INVALID_TAKE_PROFIT",
            )

        if direction == "BUY":

            if stop_loss >= entry:
                return (
                    False,
                    "INVALID_BUY_STOP_LOSS",
                )

            if take_profit <= entry:
                return (
                    False,
                    "INVALID_BUY_TAKE_PROFIT",
                )

        elif direction == "SELL":

            if stop_loss <= entry:
                return (
                    False,
                    "INVALID_SELL_STOP_LOSS",
                )

            if take_profit >= entry:
                return (
                    False,
                    "INVALID_SELL_TAKE_PROFIT",
                )

        return (
            True,
            "OK",
        )

    # ==========================================================
    # RUN BACKTEST
    # ==========================================================

    def run(
        self,
        symbol: str,
        df: pd.DataFrame,
    ) -> List:
        """
        Run a historical backtest.

        Parameters
        ----------
        symbol:
            Trading symbol, e.g. EUR/USD.

        df:
            OHLCV dataframe containing:

                datetime
                open
                high
                low
                close
                volume

        Returns
        -------
        List
            Completed simulated trades.
        """

        self.reset()

        # ------------------------------------------------------
        # Validate dataframe
        # ------------------------------------------------------

        if df is None:
            return []

        if df.empty:
            return []

        required_columns = {
            "open",
            "high",
            "low",
            "close",
        }

        missing = (
            required_columns
            .difference(df.columns)
        )

        if missing:

            raise ValueError(
                "Backtester dataframe is "
                "missing required columns: "
                f"{sorted(missing)}"
            )

        # ------------------------------------------------------
        # Clean dataframe
        # ------------------------------------------------------

        data = df.copy()

        if "datetime" in data.columns:

            try:

                data["datetime"] = (
                    pd.to_datetime(
                        data["datetime"]
                    )
                )

            except Exception:

                pass

        # ------------------------------------------------------
        # Chronological ordering
        # ------------------------------------------------------

        if "datetime" in data.columns:

            data = (
                data
                .sort_values(
                    "datetime"
                )
                .reset_index(
                    drop=True
                )
            )

        else:

            data = (
                data
                .reset_index(
                    drop=True
                )
            )

        # ------------------------------------------------------
        # Minimum history
        # ------------------------------------------------------

        if len(data) < 50:

            print(
                "BACKTEST ABORTED: "
                f"only {len(data)} candles "
                "available; minimum is 50."
            )

            return []

        print(
            f"BACKTEST STARTED: "
            f"{len(data)} candles"
        )

        # ------------------------------------------------------
        # Main candle loop
        # ------------------------------------------------------

        for i in range(
            50,
            len(data),
        ):

            history = data.iloc[
                : i + 1
            ]

            candle = history.iloc[-1]

            # --------------------------------------------------
            # Current candle time
            # --------------------------------------------------

            if "datetime" in data.columns:

                candle_time = (
                    candle["datetime"]
                )

            else:

                candle_time = i

            # --------------------------------------------------
            # Manage existing trade FIRST
            # --------------------------------------------------

            if (
                self.simulator
                .has_open_trade()
            ):

                closed = (
                    self.simulator
                    .update_trade(
                        high=float(
                            candle["high"]
                        ),
                        low=float(
                            candle["low"]
                        ),
                        candle_index=i,
                        candle_time=(
                            candle_time
                        ),
                    )
                )

                if closed is not None:

                    self.balance += float(
                        closed.profit
                    )

                    self.trade_history.append(
                        closed
                    )

            # --------------------------------------------------
            # Generate signal
            # --------------------------------------------------

            signal = generate_signal(
                symbol,
                history,
            )

            # --------------------------------------------------
            # Validate signal
            # --------------------------------------------------

            allowed, reason = (
                self.can_trade(
                    signal
                )
            )

            # --------------------------------------------------
            # Open new trade
            # --------------------------------------------------

            if (
                allowed
                and not (
                    self.simulator
                    .has_open_trade()
                )
            ):

                direction = (
                    self._signal_direction(
                        signal
                    )
                )

                entry = float(
                    self._get_signal_price(
                        signal,
                        "entry",
                    )
                )

                stop_loss = float(
                    self._get_signal_price(
                        signal,
                        "stop_loss",
                        "sl",
                    )
                )

                take_profit = float(
                    self._get_signal_price(
                        signal,
                        "take_profit",
                        "tp1",
                    )
                )

                # --------------------------------------------------
                # Position sizing
                # --------------------------------------------------

                if self.lot_size is not None:

                    trade_lot_size = (
                        self.lot_size
                    )

                else:

                    pip_size = (
                        self.simulator
                        .pip_size(
                            symbol
                        )
                    )

                    stop_distance = abs(
                        entry
                        - stop_loss
                    )

                    stop_loss_pips = (
                        stop_distance
                        / pip_size
                    )

                    trade_lot_size = (
                        self.calculate_lot_size(
                            stop_loss_pips
                        )
                    )

                if trade_lot_size > 0:

                    self.simulator.open_trade(
                        symbol=symbol,
                        direction=direction,
                        entry=entry,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        candle_index=i,
                        candle_time=candle_time,
                        lot_size=(
                            trade_lot_size
                        ),
                    )

            # --------------------------------------------------
            # Progress output
            # --------------------------------------------------

            if i % 100 == 0:

                print(
                    f"Processed "
                    f"{i}/{len(data)} candles"
                )

        # ------------------------------------------------------
        # Close remaining trade
        # ------------------------------------------------------

        if (
            self.simulator
            .has_open_trade()
        ):

            last = data.iloc[-1]

            if "datetime" in data.columns:

                last_time = (
                    last["datetime"]
                )

            else:

                last_time = (
                    len(data) - 1
                )

            closed = (
                self.simulator
                .close_trade(
                    price=float(
                        last["close"]
                    ),
                    candle_index=(
                        len(data) - 1
                    ),
                    candle_time=last_time,
                    reason="END_OF_DATA",
                )
            )

            if closed is not None:

                self.balance += float(
                    closed.profit
                )

                self.trade_history.append(
                    closed
                )

        print(
            "BACKTEST COMPLETE"
        )

        return self.trade_history

    # ==========================================================
    # BASIC STATISTICS
    # ==========================================================

    @property
    def total_trades(self) -> int:

        return len(
            self.trade_history
        )

    @property
    def winners(self) -> int:

        return sum(
            1
            for trade in self.trade_history
            if float(trade.profit) > 0
        )

    @property
    def losers(self) -> int:

        return sum(
            1
            for trade in self.trade_history
            if float(trade.profit) <= 0
        )

    @property
    def total_profit(self) -> float:

        return sum(
            float(trade.profit)
            for trade in self.trade_history
        )

    @property
    def gross_profit(self) -> float:

        return sum(
            float(trade.profit)
            for trade in self.trade_history
            if float(trade.profit) > 0
        )

    @property
    def gross_loss(self) -> float:

        return abs(
            sum(
                float(trade.profit)
                for trade in self.trade_history
                if float(trade.profit) < 0
            )
        )

    @property
    def win_rate(self) -> float:

        if self.total_trades == 0:
            return 0.0

        return (
            self.winners
            /
            self.total_trades
            *
            100.0
        )

    @property
    def profit_factor(self) -> float:

        if self.gross_loss <= 0:

            if self.gross_profit > 0:
                return float("inf")

            return 0.0

        return (
            self.gross_profit
            /
            self.gross_loss
        )

    @property
    def average_win(self) -> float:

        if self.winners == 0:
            return 0.0

        return (
            self.gross_profit
            /
            self.winners
        )

    @property
    def average_loss(self) -> float:

        if self.losers == 0:
            return 0.0

        losing_profit = sum(
            float(trade.profit)
            for trade in self.trade_history
            if float(trade.profit) <= 0
        )

        return (
            losing_profit
            /
            self.losers
        )

    # ==========================================================
    # SUMMARY
    # ==========================================================

    def summary(self) -> dict:
        """
        Return a complete backtest performance summary.
        """

        profit = self.total_profit

        ending_balance = (
            self.initial_balance
            + profit
        )

        profit_factor = (
            self.profit_factor
        )

        return {

            "initial_balance":
                round(
                    self.initial_balance,
                    2,
                ),

            "ending_balance":
                round(
                    ending_balance,
                    2,
                ),

            "total_trades":
                self.total_trades,

            "winning_trades":
                self.winners,

            "losing_trades":
                self.losers,

            "win_rate":
                round(
                    self.win_rate,
                    2,
                ),

            "gross_profit":
                round(
                    self.gross_profit,
                    2,
                ),

            "gross_loss":
                round(
                    self.gross_loss,
                    2,
                ),

            "profit_factor":
                (
                    round(
                        profit_factor,
                        2,
                    )
                    if profit_factor != float(
                        "inf"
                    )
                    else float("inf")
                ),

            "profit":
                round(
                    profit,
                    2,
                ),
        }