"""
Trading Dashboard for TrendGuard AI.
"""


class TradingDashboard:


    def __init__(
        self,
        account,
        portfolio,
        performance,
        risk_report
    ):

        self.account = account
        self.portfolio = portfolio
        self.performance = performance
        self.risk_report = risk_report



    def get_account_summary(self):

        return {

            "balance":
                self.account.balance,

            "open_trades":
                self.portfolio.get_open_trade_count(),

            "closed_trades":
                self.portfolio.get_closed_trade_count()
        }



    def get_market_status(self):

        return {

            "active_positions":
                self.portfolio.get_open_trades(),

            "account_status":
                self.risk_report.account_health()
        }



    def get_full_dashboard(self):

        return {

            "account":
                self.get_account_summary(),

            "market":
                self.get_market_status(),

            "performance":
                self.performance,

            "risk":
                self.risk_report.report()
        }