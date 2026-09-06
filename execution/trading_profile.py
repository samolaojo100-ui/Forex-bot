"""
Trading Profile for TrendGuard AI.

Stores user trading configuration.
"""


class TradingProfile:

    def __init__(
        self,
        user_id="default",
        mode="AUTO",
        risk_percent=1,
        max_trades_per_day=3,
        max_daily_trades=None,
        max_drawdown_percent=5
    ):

        self.user_id = user_id

        self.mode = mode

        self.risk_percent = risk_percent

        # Support both names
        if max_daily_trades is not None:
            self.max_trades_per_day = max_daily_trades
        else:
            self.max_trades_per_day = max_trades_per_day

        self.max_drawdown_percent = max_drawdown_percent


    def can_trade(self):

        if self.mode not in [
            "SIGNAL",
            "AUTO"
        ]:
            return False, "Invalid trading mode."


        if (
            self.max_trades_per_day < 1
            or self.max_trades_per_day > 5
        ):
            return False, "Trade limit must be between 1 and 5."


        if (
            self.risk_percent < 1
            or self.risk_percent > 2
        ):
            return False, "Risk must be between 1% and 2%."


        return True, "Profile approved."