"""
Risk Report Analyzer for TrendGuard AI.

Analyzes account risk and trading exposure.
"""


class RiskReport:


    def __init__(self, trades, account):

        self.trades = trades
        self.account = account



    def total_risk(self):

        risk = 0

        for trade in self.trades:

            risk += (
                trade.risk_percent
            )

        return round(risk, 2)



    def total_profit(self):

        return round(
            sum(
                trade.profit
                for trade in self.trades
            ),
            5
        )



    def losing_streak(self):

        streak = 0
        maximum = 0


        for trade in self.trades:

            if trade.profit < 0:

                streak += 1

                maximum = max(
                    maximum,
                    streak
                )

            else:

                streak = 0


        return maximum



    def account_health(self):

        balance = self.account.balance


        if balance <= 0:

            return "CRITICAL"


        if self.total_risk() > 5:

            return "HIGH RISK"


        return "HEALTHY"



    def report(self):

        return {

            "balance":
                self.account.balance,

            "total_risk":
                self.total_risk(),

            "profit":
                self.total_profit(),

            "max_losing_streak":
                self.losing_streak(),

            "status":
                self.account_health()
        }