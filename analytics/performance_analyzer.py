"""
Performance Analyzer for TrendGuard AI
"""


class PerformanceAnalyzer:

    def __init__(self, trades=None):

        if trades is None:
            self.trades = []
        else:
            self.trades = trades


    def add_trade(self, trade):

        self.trades.append(trade)


    def summary(self):

        total_trades = len(self.trades)

        closed_trades = [
            trade
            for trade in self.trades
            if trade.get("status") == "CLOSED"
        ]


        winning_trades = [
            trade
            for trade in closed_trades
            if trade.get("profit", 0) > 0
        ]


        losing_trades = [
            trade
            for trade in closed_trades
            if trade.get("profit", 0) < 0
        ]


        total_profit = sum(
            trade.get("profit", 0)
            for trade in closed_trades
        )


        win_rate = 0

        if len(closed_trades) > 0:
            win_rate = (
                len(winning_trades)
                /
                len(closed_trades)
            ) * 100


        return {
            "total_trades": total_trades,
            "executed_trades": len(
                [
                    trade
                    for trade in self.trades
                    if trade.get("status") == "EXECUTED"
                ]
            ),
            "closed_trades": len(closed_trades),
            "winning_trades": len(winning_trades),
            "losing_trades": len(losing_trades),
            "total_profit": total_profit,
            "win_rate": win_rate
        }