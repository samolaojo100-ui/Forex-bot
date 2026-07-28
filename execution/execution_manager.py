"""
Execution Manager for TrendGuard AI.

Controls whether trades are allowed
before sending them to the executor.
"""


class ExecutionManager:

    def __init__(
        self,
        mode="SIGNAL",
        max_trades_per_day=5,
        risk_percent=1
    ):

        self.mode = mode
        self.max_trades_per_day = max_trades_per_day
        self.risk_percent = risk_percent

        self.trades_today = 0


    def can_execute(self, trade):

        if self.trades_today >= self.max_trades_per_day:
            return False, "Daily trade limit reached."


        if trade.confidence < 70:
            return False, "Confidence below minimum."


        return True, "Approved"


    def record_trade(self):

        self.trades_today += 1