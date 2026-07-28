"""
Trading profile settings for TrendGuard AI.

Stores user trading preferences.
"""


class TradingProfile:

    def __init__(
        self,
        user_id,
        mode="SIGNAL",
        max_trades_per_day=5,
        risk_percent=1,
        max_drawdown_percent=50
    ):

        self.user_id = user_id

        # SIGNAL = send signals only
        # AUTO = execute trades
        self.mode = mode

        # Maximum number of trades allowed daily
        self.max_trades_per_day = max_trades_per_day

        # Risk per trade
        self.risk_percent = risk_percent

        # Stop trading after this loss percentage
        self.max_drawdown_percent = max_drawdown_percent


    def can_trade(self):

        if self.mode not in ["SIGNAL", "AUTO"]:
            return False, "Invalid trading mode."


        if self.max_trades_per_day < 1 or self.max_trades_per_day > 5:
            return False, "Trade limit must be between 1 and 5."


        if self.risk_percent < 1 or self.risk_percent > 2:
            return False, "Risk must be between 1% and 2."


        return True, "Profile approved."