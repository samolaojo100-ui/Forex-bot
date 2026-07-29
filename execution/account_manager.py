"""
Account Manager for TrendGuard AI.

Tracks account balance and trading status.
"""


class AccountManager:

    def __init__(
        self,
        user_id="default",
        starting_balance=100
    ):

        self.user_id = user_id

        self.starting_balance = starting_balance

        self.balance = starting_balance

        self.status = "ACTIVE"



    def update_balance(self, new_balance):

        self.balance = new_balance



    def get_profit_loss(self):

        return self.balance - self.starting_balance



    def get_profit_loss_percent(self):

        if self.starting_balance == 0:
            return 0

        return (
            (self.balance - self.starting_balance)
            /
            self.starting_balance
        ) * 100



    def stop_trading(self):

        self.status = "STOPPED"



    def can_trade(self):

        if self.status != "ACTIVE":

            return False, "Account trading stopped."


        return True, "Account active."