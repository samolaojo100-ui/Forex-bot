"""
Risk Manager for TrendGuard AI.

Handles position sizing and account protection.
"""


class RiskManager:

    def __init__(
        self,
        balance,
        risk_percent=1,
        max_drawdown_percent=50
    ):

        self.balance = balance
        self.risk_percent = risk_percent
        self.max_drawdown_percent = max_drawdown_percent


    def calculate_risk_amount(self):

        """
        Calculate maximum money allowed to lose
        on one trade.
        """

        return self.balance * (self.risk_percent / 100)


    def calculate_lot_size(
        self,
        stop_loss_pips,
        pip_value=10
    ):

        """
        Basic lot size calculation.
        """

        risk_amount = self.calculate_risk_amount()

        if stop_loss_pips <= 0:
            return 0


        lot_size = risk_amount / (stop_loss_pips * pip_value)

        return round(lot_size, 2)


    def can_continue_trading(
        self,
        current_balance
    ):

        loss_percent = (
            (self.balance - current_balance)
            / self.balance
        ) * 100


        if loss_percent >= self.max_drawdown_percent:
            return False, "Maximum drawdown reached."


        return True, "Trading allowed."