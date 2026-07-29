"""
Strategy Manager for TrendGuard AI.

Selects the most appropriate trading strategy
based on current market conditions.
"""


class StrategyManager:

    def __init__(self):

        self.available_strategies = [
            "TREND",
            "BREAKOUT",
            "SCALPING",
            "REVERSAL",
            "RANGE"
        ]

        self.current_strategy = "TREND"

    def get_available_strategies(self):
        """
        Return all supported strategies.
        """

        return self.available_strategies

    def get_current_strategy(self):
        """
        Return the currently selected strategy.
        """

        return self.current_strategy

    def set_strategy(self, strategy):
        """
        Manually select a strategy.
        """

        strategy = strategy.upper()

        if strategy not in self.available_strategies:
            return False

        self.current_strategy = strategy

        return True

    def choose_strategy(
        self,
        trend_strength,
        volatility,
        rsi
    ):
        """
        Automatically choose a strategy.
        """

        if trend_strength >= 70:
            self.current_strategy = "TREND"

        elif volatility >= 80:
            self.current_strategy = "BREAKOUT"

        elif volatility >= 60:
            self.current_strategy = "SCALPING"

        elif rsi >= 75 or rsi <= 25:
            self.current_strategy = "REVERSAL"

        else:
            self.current_strategy = "RANGE"

        return self.current_strategy

    def reset(self):
        """
        Reset to default strategy.
        """

        self.current_strategy = "TREND"