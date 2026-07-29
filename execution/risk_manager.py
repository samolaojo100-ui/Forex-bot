"""
Risk Manager for TrendGuard AI.

Handles risk calculation and trading protection.
"""


class RiskManager:

    def __init__(
        self,
        account,
        risk_percent=1
    ):

        self.account = account
        self.risk_percent = risk_percent


    def calculate_risk_amount(self):
        """
        Calculate money risk per trade.
        """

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
        """
        Calculate lot size based on stop loss.

        Simple forex calculation:
        risk amount divided by pip risk.
        """

        if stop_loss_pips <= 0:
            return 0


        risk_amount = self.calculate_risk_amount()


        lot_size = (
            risk_amount /
            (stop_loss_pips * 10)
        )


        # minimum lot
        if lot_size < 0.01:
            lot_size = 0.01


        return round(
            lot_size,
            2
        )


    def can_continue_trading(self):
        """
        Check if trading is allowed.
        """

        if self.account.balance <= 0:

            return False, "Account balance exhausted."


        return True, "Trading allowed."