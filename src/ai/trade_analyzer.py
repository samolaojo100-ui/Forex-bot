import pandas as pd


class TradeAnalyzer:

    def __init__(self, trades_df):
        self.trades = trades_df.copy()

    def summary(self):

        if self.trades.empty:
            return {
                "total_trades": 0,
                "wins": 0,
                "losses": 0,
                "win_rate": 0,
                "average_win": 0,
                "average_loss": 0,
                "profit_factor": 0
            }

        wins = self.trades[self.trades["pnl"] > 0]
        losses = self.trades[self.trades["pnl"] <= 0]

        total_trades = len(self.trades)
        total_wins = len(wins)
        total_losses = len(losses)

        win_rate = (
            total_wins / total_trades * 100
            if total_trades > 0
            else 0
        )

        average_win = (
            wins["pnl"].mean()
            if total_wins > 0
            else 0
        )

        average_loss = (
            losses["pnl"].mean()
            if total_losses > 0
            else 0
        )

        gross_profit = wins["pnl"].sum()
        gross_loss = abs(losses["pnl"].sum())

        if gross_loss == 0:
            profit_factor = float("inf")
        else:
            profit_factor = gross_profit / gross_loss

        return {
            "total_trades": total_trades,
            "wins": total_wins,
            "losses": total_losses,
            "win_rate": round(win_rate, 2),
            "average_win": round(average_win, 2),
            "average_loss": round(average_loss, 2),
            "profit_factor": round(profit_factor, 2)
        }

    def print_report(self):

        report = self.summary()

        print("\n========== AI TRADE ANALYZER ==========")

        print(f"Total Trades : {report['total_trades']}")
        print(f"Wins         : {report['wins']}")
        print(f"Losses       : {report['losses']}")
        print(f"Win Rate     : {report['win_rate']}%")
        print(f"Average Win  : {report['average_win']}")
        print(f"Average Loss : {report['average_loss']}")
        print(f"ProfitFactor : {report['profit_factor']}")

        print("=======================================\n")