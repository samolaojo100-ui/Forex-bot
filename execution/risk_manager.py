"""
Risk Manager for TrendGuard AI.

Handles risk calculation and trading protection.
"""


class RiskManager:


    def __init__(
        self,
        account,
        risk_percent=1,
        max_drawdown_percent=10
    ):

        self.account = account
        self.risk_percent = risk_percent
        self.max_drawdown_percent = max_drawdown_percent



    def calculate_risk_amount(self):

        balance = self.account.balance

        risk_amount = (
            balance *
            self.risk_percent /
            100
        )

        return risk_amount



    def calculate_lot_size(
        self,
        stop_loss_pips
    ):

        if stop_loss_pips <= 0:

            return 0


        risk_amount = self.calculate_risk_amount()


        lot_size = (
            risk_amount /
            (stop_loss_pips * 10)
        )


        if lot_size < 0.01:

            lot_size = 0.01


        return round(
            lot_size,
            2
        )



    def can_continue_trading(self):

        if self.account.balance <= 0:

            return False, "Account balance exhausted."


        return True, "Trading allowed."