"""
Market Data Manager for TrendGuard AI.

Provides market prices and candle data.
Currently uses simulated market data.
Later this module will connect directly to MetaTrader 5.
"""

from datetime import datetime


class MarketData:

    def __init__(self):

        self.symbol = "GBPUSD"

        self.bid = 1.2698
        self.ask = 1.2700

        self.last_update = datetime.utcnow()

        self.candles = [
            {
                "time": "2026-07-28 10:00",
                "open": 1.2680,
                "high": 1.2705,
                "low": 1.2675,
                "close": 1.2700,
                "volume": 1250
            },
            {
                "time": "2026-07-28 10:05",
                "open": 1.2700,
                "high": 1.2710,
                "low": 1.2695,
                "close": 1.2708,
                "volume": 980
            },
            {
                "time": "2026-07-28 10:10",
                "open": 1.2708,
                "high": 1.2715,
                "low": 1.2702,
                "close": 1.2712,
                "volume": 1045
            }
        ]

    def get_symbol(self):
        """
        Return current trading symbol.
        """

        return self.symbol

    def get_bid(self):
        """
        Return current bid price.
        """

        return self.bid

    def get_ask(self):
        """
        Return current ask price.
        """

        return self.ask

    def get_spread(self):
        """
        Return market spread.
        """

        return round(self.ask - self.bid, 5)

    def get_last_price(self):
        """
        Return midpoint price.
        """

        return round(
            (self.bid + self.ask) / 2,
            5
        )

    def get_last_update(self):
        """
        Return last market update time.
        """

        return self.last_update

    def get_candles(self):
        """
        Return all simulated candles.
        """

        return self.candles

    def get_latest_candle(self):
        """
        Return most recent candle.
        """

        if len(self.candles) == 0:
            return None

        return self.candles[-1]

    def refresh(self):
        """
        Simulate a market refresh.
        Later this will pull live MT5 data.
        """

        self.last_update = datetime.utcnow()

        return True