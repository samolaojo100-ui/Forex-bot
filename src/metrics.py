# placeholder
import pandas as pd
import numpy as np


def calculate_metrics(trades, starting_balance=10000):

    if trades.empty:
        return {
            "trades": 0,
            "win_rate": 0,
            "profit_factor": 0,
            "total_pnl": 0
        }


    total_trades = len(trades)

    wins = trades[trades.pnl > 0]
    losses = trades[trades.pnl < 0]


    win_rate = (
        len(wins) / total_trades
    ) * 100


    gross_profit = wins.pnl.sum()

    gross_loss = abs(
        losses.pnl.sum()
    )


    profit_factor = (
        gross_profit / gross_loss
        if gross_loss != 0
        else 0
    )


    avg_win = (
        wins.pnl.mean()
        if len(wins)
        else 0
    )


    avg_loss = (
        losses.pnl.mean()
        if len(losses)
        else 0
    )


    expectancy = (
        (win_rate/100)*avg_win
        +
        ((100-win_rate)/100)*avg_loss
    )


    equity = starting_balance + trades.pnl.cumsum()

    peak = equity.cummax()

    drawdown = equity - peak

    max_drawdown = drawdown.min()



    return {

        "trades":
            total_trades,

        "win_rate":
            round(win_rate,2),

        "profit_factor":
            round(profit_factor,2),

        "total_pnl":
            round(trades.pnl.sum(),2),

        "average_win":
            round(avg_win,2),

        "average_loss":
            round(avg_loss,2),

        "expectancy":
            round(expectancy,2),

        "max_drawdown":
            round(max_drawdown,2)

    }