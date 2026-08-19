import pandas as pd
import numpy as np


def calculate_metrics(trades):

    if len(trades) == 0:
        return {
            "trades":0,
            "win_rate":0,
            "profit_factor":0
        }

    wins = trades[trades.pnl > 0]
    losses = trades[trades.pnl < 0]

    win_rate = len(wins)/len(trades)

    gross_profit = wins.pnl.sum()
    gross_loss = abs(losses.pnl.sum())

    profit_factor = (
        gross_profit/gross_loss
        if gross_loss != 0
        else 0
    )

    return {
        "trades": len(trades),
        "win_rate": round(win_rate*100,2),
        "profit_factor": round(profit_factor,2),
        "net_profit": round(trades.pnl.sum(),5)
    }# placeholder
