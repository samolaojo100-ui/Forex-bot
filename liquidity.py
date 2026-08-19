from dataclasses import dataclass
from typing import List
import pandas as pd


# ==========================================================
# Data Classes
# ==========================================================

@dataclass
class LiquiditySweep:
    index: int
    direction: str
    level: float
    swept_price: float


@dataclass
class LiquidityLevel:
    index: int
    direction: str
    price: float


# ==========================================================
# Detector
# ==========================================================

class LiquidityDetector:

    def __init__(self, tolerance=0.0002):
        self.tolerance = tolerance


    # ------------------------------------------------------

    def equal_highs(self, df):

        highs = []

        values = df[["high"]].values

        for i in range(1, len(values)):

            h1 = values[i-1][0]
            h2 = values[i][0]

            if abs(h1-h2) <= self.tolerance:

                highs.append(
                    LiquidityLevel(
                        index=i,
                        direction="BUY_SIDE",
                        price=max(h1,h2)
                    )
                )

        return highs


    # ------------------------------------------------------

    def equal_lows(self, df):

        lows = []

        values = df[["low"]].values

        for i in range(1, len(values)):

            l1 = values[i-1][0]
            l2 = values[i][0]

            if abs(l1-l2) <= self.tolerance:

                lows.append(
                    LiquidityLevel(
                        index=i,
                        direction="SELL_SIDE",
                        price=min(l1,l2)
                    )
                )

        return lows


    # ------------------------------------------------------

    def detect_sweeps(self, df):

        sweeps = []

        highs = df["high"].values
        lows = df["low"].values
        closes = df["close"].values


        buy_levels = self.equal_highs(df)
        sell_levels = self.equal_lows(df)


        # ---------------------------
        # BUY SIDE
        # ---------------------------

        for level in buy_levels:

            start = level.index + 1

            for j in range(start, len(df)):

                if (
                    highs[j] > level.price
                    and closes[j] < level.price
                ):

                    sweeps.append(
                        LiquiditySweep(
                            index=j,
                            direction="BUY_SIDE_SWEEP",
                            level=level.price,
                            swept_price=highs[j]
                        )
                    )

                    break



        # ---------------------------
        # SELL SIDE
        # ---------------------------

        for level in sell_levels:

            start = level.index + 1

            for j in range(start, len(df)):

                if (
                    lows[j] < level.price
                    and closes[j] > level.price
                ):

                    sweeps.append(
                        LiquiditySweep(
                            index=j,
                            direction="SELL_SIDE_SWEEP",
                            level=level.price,
                            swept_price=lows[j]
                        )
                    )

                    break


        return sweeps



# ==========================================================
# Public API
# ==========================================================

def detect_liquidity_sweeps(df):

    detector = LiquidityDetector()

    return detector.detect_sweeps(df)