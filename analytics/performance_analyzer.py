"""
Performance Analyzer for TrendGuard AI.

Calculates trading performance statistics.
"""


class PerformanceAnalyzer:


    def __init__(self, trades):

        self.trades = trades



    def total_trades(self):

        return len(self.trades)



    def winning_trades(self):

        return [
            trade for trade in self.trades
            if trade.profit > 0
        ]



    def losing_trades(self):

        return [
            trade for trade in self.trades
            if trade.profit < 0
        ]



    def win_rate(self):

        total = self.total_trades()

        if total == 0:
            return 0


        wins = len(
            self.winning_trades()
        )


        return round(
            (wins / total) * 100,
            2
        )



    def total_profit(self):

        return round(
            sum(
                trade.profit
                for trade in self.trades
            ),
            5
        )



    def average_profit(self):

        total = self.total_trades()

        if total == 0:
            return 0


        return round(
            self.total_profit() / total,
            5
        )



    def profit_factor(self):

        profit = sum(
            trade.profit
            for trade in self.winning_trades()
        )


        loss = abs(
            sum(
                trade.profit
                for trade in self.losing_trades()
            )
        )


        if loss == 0:
            return profit


        return round(
            profit / loss,
            2
        )



    def report(self):

        return {

            "total_trades":
                self.total_trades(),

            "winning_trades":
                len(self.winning_trades()),

            "losing_trades":
                len(self.losing_trades()),

            "win_rate":
                self.win_rate(),

            "total_profit":
                self.total_profit(),

            "average_profit":
                self.average_profit(),

            "profit_factor":
                self.profit_factor()
        }