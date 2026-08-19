# src/paper_trader.py

"""
Paper Trading Engine
====================

Educational/simulation-only trading engine.

This module does NOT connect to a broker.
It does NOT place real orders.
It uses virtual money to simulate trades from the
existing strategy signals.

Responsibilities:
    - Accept strategy signals
    - Apply risk rules
    - Open virtual trades
    - Manage virtual SL/TP
    - Track open positions
    - Close positions
    - Calculate virtual P&L
    - Record every paper trade
    - Save paper-trading results

The live broker/execution layer is intentionally separate.
"""


from __future__ import annotations


import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional

import pandas as pd


# ==========================================================
# PAPER POSITION
# ==========================================================


@dataclass
class PaperPosition:

    trade_id: int

    symbol: str

    direction: str

    entry_time: object

    entry_price: float

    stop_loss: float

    take_profit: float

    position_size: float

    risk_amount: float

    confidence: float

    ai_level: str

    ai_decision: str

    status: str = "OPEN"

    exit_time: Optional[object] = None

    exit_price: Optional[float] = None

    pnl: float = 0.0

    R: float = 0.0

    exit_reason: Optional[str] = None


# ==========================================================
# PAPER TRADING ENGINE
# ==========================================================


class PaperTradingEngine:

    def __init__(
        self,
        starting_balance: float = 10000.0,
        risk_percent: float = 1.0,
        max_open_trades: int = 2,
        max_daily_loss_percent: float = 3.0,
        atr_sl_multiplier: float = 1.8,
        atr_tp_multiplier: float = 3.0,
        max_bars_hold: int = 60,
        output_dir: str = "reports"
    ):

        self.starting_balance = float(
            starting_balance
        )

        self.balance = float(
            starting_balance
        )

        self.risk_percent = float(
            risk_percent
        )

        self.max_open_trades = int(
            max_open_trades
        )

        self.max_daily_loss_percent = float(
            max_daily_loss_percent
        )

        self.atr_sl_multiplier = float(
            atr_sl_multiplier
        )

        self.atr_tp_multiplier = float(
            atr_tp_multiplier
        )

        self.max_bars_hold = int(
            max_bars_hold
        )

        self.output_dir = output_dir

        os.makedirs(
            self.output_dir,
            exist_ok=True
        )

        self.open_positions = []

        self.closed_positions = []

        self.trade_counter = 0

        self.daily_start_balance = (
            self.balance
        )

        self.current_day = None

        self.trading_halted = False


    # ======================================================
    # RESET DAILY RISK
    # ======================================================


    def _update_day(
        self,
        timestamp
    ):

        try:

            day = pd.Timestamp(
                timestamp
            ).date()

        except Exception:

            day = None


        if day != self.current_day:

            self.current_day = day

            self.daily_start_balance = (
                self.balance
            )

            self.trading_halted = False


    # ======================================================
    # DAILY LOSS GUARD
    # ======================================================


    def _daily_loss_exceeded(self):

        if self.daily_start_balance <= 0:

            return True


        loss = (

            self.daily_start_balance
            -
            self.balance

        )


        loss_percent = (

            loss
            /
            self.daily_start_balance
            *
            100

        )


        return (
            loss_percent
            >=
            self.max_daily_loss_percent
        )


    # ======================================================
    # SAME SYMBOL GUARD
    # ======================================================


    def _has_symbol_position(
        self,
        symbol
    ):

        for position in self.open_positions:

            if (
                position.symbol == symbol
                and
                position.status == "OPEN"
            ):

                return True


        return False


    # ======================================================
    # POSITION LIMIT
    # ======================================================


    def can_open_trade(
        self,
        symbol,
        timestamp
    ):

        self._update_day(
            timestamp
        )


        if self.trading_halted:

            return False


        if self._daily_loss_exceeded():

            self.trading_halted = True

            return False


        if len(
            self.open_positions
        ) >= self.max_open_trades:

            return False


        if self._has_symbol_position(
            symbol
        ):

            return False


        return True


    # ======================================================
    # POSITION SIZE
    # ======================================================


    def calculate_position_size(
        self,
        entry,
        stop_loss
    ):

        risk_distance = abs(
            entry - stop_loss
        )


        if risk_distance <= 0:

            return 0.0, 0.0


        risk_amount = (

            self.balance
            *
            self.risk_percent
            /
            100.0

        )


        position_size = (

            risk_amount
            /
            risk_distance

        )


        return (
            position_size,
            risk_amount
        )


    # ======================================================
    # OPEN PAPER TRADE
    # ======================================================


    def open_trade(
        self,
        symbol,
        timestamp,
        entry_price,
        atr,
        confidence=0,
        ai_level="UNKNOWN",
        ai_decision="UNKNOWN"
    ):

        if not self.can_open_trade(
            symbol,
            timestamp
        ):

            return None


        try:

            entry_price = float(
                entry_price
            )

            atr = float(
                atr
            )

        except Exception:

            return None


        if entry_price <= 0:

            return None


        if atr <= 0:

            return None


        stop_loss = (

            entry_price
            -
            atr
            *
            self.atr_sl_multiplier

        )


        take_profit = (

            entry_price
            +
            atr
            *
            self.atr_tp_multiplier

        )


        position_size, risk_amount = (
            self.calculate_position_size(
                entry_price,
                stop_loss
            )
        )


        if position_size <= 0:

            return None


        self.trade_counter += 1


        position = PaperPosition(

            trade_id=self.trade_counter,

            symbol=symbol,

            direction="BUY",

            entry_time=timestamp,

            entry_price=round(
                entry_price,
                5
            ),

            stop_loss=round(
                stop_loss,
                5
            ),

            take_profit=round(
                take_profit,
                5
            ),

            position_size=round(
                position_size,
                2
            ),

            risk_amount=round(
                risk_amount,
                2
            ),

            confidence=float(
                confidence
            ),

            ai_level=str(
                ai_level
            ),

            ai_decision=str(
                ai_decision
            )

        )


        self.open_positions.append(
            position
        )


        print(
            f"[PAPER] OPEN #{position.trade_id} "
            f"{symbol} BUY "
            f"entry={position.entry_price} "
            f"SL={position.stop_loss} "
            f"TP={position.take_profit}"
        )


        return position


    # ======================================================
    # CLOSE POSITION
    # ======================================================


    def close_trade(
        self,
        position,
        timestamp,
        exit_price,
        reason
    ):

        if position.status != "OPEN":

            return


        exit_price = float(
            exit_price
        )


        pnl = (

            exit_price
            -
            position.entry_price

        ) * position.position_size


        risk_amount = (
            position.risk_amount
        )


        if risk_amount > 0:

            R = (
                pnl
                /
                risk_amount
            )

        else:

            R = 0.0


        position.exit_time = (
            timestamp
        )

        position.exit_price = round(
            exit_price,
            5
        )

        position.pnl = round(
            pnl,
            2
        )

        position.R = round(
            R,
            2
        )

        position.exit_reason = (
            reason
        )

        position.status = "CLOSED"


        self.balance += pnl


        if self._daily_loss_exceeded():

            self.trading_halted = True


        self.closed_positions.append(
            position
        )


        print(
            f"[PAPER] CLOSE #{position.trade_id} "
            f"{position.symbol} "
            f"reason={reason} "
            f"exit={exit_price:.5f} "
            f"PnL={pnl:.2f} "
            f"R={R:.2f} "
            f"balance={self.balance:.2f}"
        )


    # ======================================================
    # MANAGE OPEN POSITIONS
    # ======================================================


    def update(
        self,
        timestamp,
        high,
        low,
        close
    ):

        self._update_day(
            timestamp
        )


        high = float(high)

        low = float(low)

        close = float(close)


        for position in list(
            self.open_positions
        ):

            if position.status != "OPEN":

                continue


            # ----------------------------------------------
            # STOP LOSS
            # ----------------------------------------------

            if low <= position.stop_loss:

                self.close_trade(

                    position=position,

                    timestamp=timestamp,

                    exit_price=position.stop_loss,

                    reason="STOP_LOSS"

                )

                continue


            # ----------------------------------------------
            # TAKE PROFIT
            # ----------------------------------------------

            if high >= position.take_profit:

                self.close_trade(

                    position=position,

                    timestamp=timestamp,

                    exit_price=position.take_profit,

                    reason="TAKE_PROFIT"

                )

                continue


        self.open_positions = [

            position

            for position in self.open_positions

            if position.status == "OPEN"

        ]


    # ======================================================
    # FORCE CLOSE ALL
    # ======================================================


    def close_all(
        self,
        timestamp,
        price,
        reason="END_OF_SESSION"
    ):

        for position in list(
            self.open_positions
        ):

            if position.status == "OPEN":

                self.close_trade(

                    position=position,

                    timestamp=timestamp,

                    exit_price=price,

                    reason=reason

                )


        self.open_positions = []


    # ======================================================
    # PERFORMANCE
    # ======================================================


    def performance(self):

        trades = self.closed_positions


        if not trades:

            return {

                "trades": 0,

                "wins": 0,

                "losses": 0,

                "win_rate": 0.0,

                "total_pnl": 0.0,

                "average_win": 0.0,

                "average_loss": 0.0,

                "profit_factor": 0.0,

                "expectancy": 0.0,

                "balance": round(
                    self.balance,
                    2
                ),

                "return_percent": 0.0

            }


        pnls = [

            float(
                trade.pnl
            )

            for trade in trades

        ]


        wins = [

            pnl

            for pnl in pnls

            if pnl > 0

        ]


        losses = [

            pnl

            for pnl in pnls

            if pnl < 0

        ]


        total = len(
            pnls
        )


        win_rate = (

            len(wins)
            /
            total
            *
            100

        )


        gross_profit = sum(
            wins
        )


        gross_loss = abs(
            sum(losses)
        )


        if gross_loss > 0:

            profit_factor = (

                gross_profit
                /
                gross_loss

            )

        else:

            profit_factor = 0.0


        average_win = (

            sum(wins)
            /
            len(wins)

            if wins

            else 0.0

        )


        average_loss = (

            sum(losses)
            /
            len(losses)

            if losses

            else 0.0

        )


        expectancy = (

            sum(pnls)
            /
            total

        )


        return_percent = (

            (
                self.balance
                -
                self.starting_balance
            )
            /
            self.starting_balance
            *
            100

        )


        return {

            "trades": total,

            "wins": len(wins),

            "losses": len(losses),

            "win_rate": round(
                win_rate,
                2
            ),

            "total_pnl": round(
                sum(pnls),
                2
            ),

            "average_win": round(
                average_win,
                2
            ),

            "average_loss": round(
                average_loss,
                2
            ),

            "profit_factor": round(
                profit_factor,
                2
            ),

            "expectancy": round(
                expectancy,
                2
            ),

            "balance": round(
                self.balance,
                2
            ),

            "return_percent": round(
                return_percent,
                2
            )

        }


    # ======================================================
    # SAVE TRADES
    # ======================================================


    def save_trades(
        self,
        filename="paper_trades.csv"
    ):

        path = os.path.join(
            self.output_dir,
            filename
        )


        rows = [

            asdict(
                trade
            )

            for trade in self.closed_positions

        ]


        if rows:

            pd.DataFrame(
                rows
            ).to_csv(
                path,
                index=False
            )

        else:

            pd.DataFrame(
                columns=[
                    field.name
                    for field in PaperPosition.__dataclass_fields__.values()
                ]
            ).to_csv(
                path,
                index=False
            )


        return path


    # ======================================================
    # SAVE PERFORMANCE
    # ======================================================


    def save_performance(
        self,
        filename="paper_performance.json"
    ):

        path = os.path.join(
            self.output_dir,
            filename
        )


        performance = (
            self.performance()
        )


        with open(
            path,
            "w"
        ) as file:

            json.dump(
                performance,
                file,
                indent=4
            )


        return path


# ==========================================================
# SIMPLE DATAFRAME PAPER RUNNER
# ==========================================================


def run_paper_simulation(
    df,
    signals,
    ai_context=None,
    symbol="EUR/USD",
    starting_balance=10000.0,
    risk_percent=1.0
):

    """
    Run the existing strategy over historical candles
    using the paper-trading engine.

    This is deliberately separate from src/backtest.py.

    src/backtest.py:
        Research/backtesting engine.

    PaperTradingEngine:
        Simulates the execution layer and account state.
    """


    if ai_context is None:

        ai_context = {}


    engine = PaperTradingEngine(

        starting_balance=starting_balance,

        risk_percent=risk_percent

    )


    signals = list(
        signals
    )


    for i in range(
        len(df)
    ):

        row = df.iloc[i]


        timestamp = row["datetime"]


        # ----------------------------------------------
        # Manage existing paper positions first
        # ----------------------------------------------

        engine.update(

            timestamp=timestamp,

            high=row["high"],

            low=row["low"],

            close=row["close"]

        )


        # ----------------------------------------------
        # Check strategy signal
        # ----------------------------------------------

        if i >= len(signals):

            continue


        try:

            signal = int(
                signals[i]
            )

        except Exception:

            signal = 0


        if signal != 1:

            continue


        # ----------------------------------------------
        # Avoid opening at the final candle
        # ----------------------------------------------

        if i >= len(df) - 1:

            continue


        atr = row.get(
            "ATR",
            0
        )


        if pd.isna(atr):

            continue


        context = ai_context.get(
            i,
            {}
        )


        engine.open_trade(

            symbol=symbol,

            timestamp=timestamp,

            entry_price=float(
                row["close"]
            ),

            atr=float(
                atr
            ),

            confidence=context.get(
                "confidence",
                0
            ),

            ai_level=context.get(
                "level",
                "UNKNOWN"
            ),

            ai_decision=context.get(
                "decision",
                "UNKNOWN"
            )

        )


    # ----------------------------------------------
    # Close remaining virtual trades
    # ----------------------------------------------

    if len(df) > 0:

        last = df.iloc[-1]


        engine.close_all(

            timestamp=last["datetime"],

            price=float(
                last["close"]
            ),

            reason="END_OF_DATA"

        )


    engine.save_trades()

    engine.save_performance()


    return engine


# ==========================================================
# DIRECT EXECUTION
# ==========================================================


if __name__ == "__main__":

    print(
        "Paper Trading Engine"
    )

    print(
        "Simulation only."
    )

    print(
        "No broker connection."
    )