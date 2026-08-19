from dataclasses import dataclass
from typing import List

import pandas as pd


@dataclass
class SwingPoint:
    index: int
    price: float
    kind: str  # HIGH or LOW


@dataclass
class MarketStructure:
    trend: str
    swings: List[SwingPoint]


def detect_swings(
    highs: pd.Series,
    lows: pd.Series,
    left: int = 3,
    right: int = 3,
) -> List[SwingPoint]:

    swings: List[SwingPoint] = []

    highs = highs.reset_index(drop=True)
    lows = lows.reset_index(drop=True)

    for i in range(left, len(highs) - right):

        high_window = highs.iloc[i - left:i + right + 1]
        low_window = lows.iloc[i - left:i + right + 1]

        current_high = highs.iloc[i]
        current_low = lows.iloc[i]

        if current_high == high_window.max():
            swings.append(
                SwingPoint(
                    index=i,
                    price=float(current_high),
                    kind="HIGH",
                )
            )

        if current_low == low_window.min():
            swings.append(
                SwingPoint(
                    index=i,
                    price=float(current_low),
                    kind="LOW",
                )
            )

    return swings


def analyze_structure(
    df: pd.DataFrame,
    left: int = 3,
    right: int = 3,
) -> MarketStructure:

    if "high" not in df.columns or "low" not in df.columns:
        raise ValueError("DataFrame must contain 'high' and 'low' columns.")

    swings = detect_swings(
        df["high"],
        df["low"],
        left,
        right,
    )

    trend = "RANGE"

    highs = [s for s in swings if s.kind == "HIGH"]
    lows = [s for s in swings if s.kind == "LOW"]

    if len(highs) >= 2 and len(lows) >= 2:

        last_high = highs[-1].price
        prev_high = highs[-2].price

        last_low = lows[-1].price
        prev_low = lows[-2].price

        if last_high > prev_high and last_low > prev_low:
            trend = "UPTREND"

        elif last_high < prev_high and last_low < prev_low:
            trend = "DOWNTREND"

    return MarketStructure(
        trend=trend,
        swings=swings,
    )