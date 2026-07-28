"""
Risk Manager for TrendGuard AI.

Handles position sizing and account protection.
"""


class RiskManager:

    def __init__(
        self,
        account,
        risk_percent=1,
        max_drawdown_percent=50
    ):

        self.account = account
        self.risk_percent = risk_percent
        self.max_drawdown_percent = max_drawdown_percent


    def calculate_risk_amount(self):

        """
        Maximum money allowed to lose per trade.
        """

        return self.account.balance * (
            self.risk_percent / 100
        )


    def calculate_lot_size(
        self,
        stop_loss_pips,
        pip_value=10
    ):

        risk_amount = self.calculate_risk_amount()

        if stop_loss_pips <= 0:
            return 0


        lot_size = risk_amount / (
            stop_loss_pips * pip_value
        )

        return round(lot_size, 2)


    def can_continue_trading(self):

        loss_percent = (
            (
                self.account.starting_balance
                - self.account.balance
            )
            /
            self.account.starting_balance
        ) * 100


        if loss_percent >= self.max_drawdown_percent:

            self.account.stop_trading()

            return False, "Maximum drawdown reached."


        return True, "Trading allowed."