"""
Execution Manager for TrendGuard AI.

Controls trade permissions using user profile settings.
"""


class ExecutionManager:

    def __init__(self, profile):

        self.profile = profile
        self.trades_today = 0


    def can_execute(self, trade):

        # Check user profile first
        approved, message = self.profile.can_trade()

        if not approved:
            return False, message


        # Check daily trade limit
        if self.trades_today >= self.profile.max_trades_per_day:
            return False, "Daily trade limit reached."


        # Check confidence
        if trade.confidence < 70:
            return False, "Confidence below minimum."


        return True, "Approved"


    def record_trade(self):

        self.trades_today += 1