from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


# ============================================================
# STRUCTURE EVENT
# ============================================================

@dataclass
class StructureEvent:
    index: int
    event: str
    direction: str
    price: float


# ============================================================
# VALIDATION
# ============================================================

_REQUIRED_COLUMNS = {
    "high",
    "low",
    "close",
}


def _validate_dataframe(
    df: pd.DataFrame,
) -> None:

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "market structure expects a pandas DataFrame."
        )

    missing = (
        _REQUIRED_COLUMNS
        - set(df.columns)
    )

    if missing:

        raise ValueError(
            "Missing required OHLC columns: "
            f"{sorted(missing)}"
        )


# ============================================================
# FIND SWING POINTS
# ============================================================

def find_swing_points(
    df: pd.DataFrame,
    strength: int = 3,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Find local swing highs and swing lows.

    A swing high is a candle whose high is greater than
    the highs of `strength` candles on both sides.

    A swing low is a candle whose low is lower than
    the lows of `strength` candles on both sides.

    Returns:

        (
            swing_highs,
            swing_lows,
        )

    Each entry has:

        {
            "index": int,
            "price": float,
        }
    """

    _validate_dataframe(df)

    try:
        strength = int(strength)

    except (
        TypeError,
        ValueError,
    ):
        strength = 3

    strength = max(
        1,
        strength,
    )

    if len(df) < (
        strength * 2 + 1
    ):
        return (
            [],
            [],
        )

    swing_highs: list[dict[str, Any]] = []
    swing_lows: list[dict[str, Any]] = []

    for i in range(
        strength,
        len(df) - strength,
    ):

        current_high = float(
            df.iloc[i]["high"]
        )

        current_low = float(
            df.iloc[i]["low"]
        )

        left_highs = df.iloc[
            i - strength:i
        ]["high"].astype(float)

        right_highs = df.iloc[
            i + 1:i + strength + 1
        ]["high"].astype(float)

        left_lows = df.iloc[
            i - strength:i
        ]["low"].astype(float)

        right_lows = df.iloc[
            i + 1:i + strength + 1
        ]["low"].astype(float)

        # ----------------------------------------------------
        # Swing high
        # ----------------------------------------------------

        if (
            current_high
            > left_highs.max()
            and current_high
            > right_highs.max()
        ):

            swing_highs.append(
                {
                    "index": i,
                    "price": current_high,
                }
            )

        # ----------------------------------------------------
        # Swing low
        # ----------------------------------------------------

        if (
            current_low
            < left_lows.min()
            and current_low
            < right_lows.min()
        ):

            swing_lows.append(
                {
                    "index": i,
                    "price": current_low,
                }
            )

    return (
        swing_highs,
        swing_lows,
    )


# ============================================================
# ANALYZE MARKET STRUCTURE
# ============================================================

def analyze_structure(
    df: pd.DataFrame,
    strength: int = 3,
) -> list[StructureEvent]:
    """
    Analyze swing structure.

    Events:

        HH     Higher High
        LH     Lower High
        HL     Higher Low
        LL     Lower Low

        BOS    Break of Structure
        CHOCH  Change of Character

    Returns a chronological list of StructureEvent objects.
    """

    _validate_dataframe(df)

    events: list[StructureEvent] = []

    swing_highs, swing_lows = (
        find_swing_points(
            df,
            strength=strength,
        )
    )

    if (
        len(swing_highs) < 1
        and len(swing_lows) < 1
    ):
        return events

    # --------------------------------------------------------
    # Combine swing points chronologically.
    # --------------------------------------------------------

    points: list[
        tuple[int, str, float]
    ] = []

    for swing in swing_highs:

        points.append(
            (
                int(swing["index"]),
                "HIGH",
                float(swing["price"]),
            )
        )

    for swing in swing_lows:

        points.append(
            (
                int(swing["index"]),
                "LOW",
                float(swing["price"]),
            )
        )

    points.sort(
        key=lambda item: item[0]
    )

    previous_high: float | None = None
    previous_low: float | None = None

    trend: str | None = None

    # --------------------------------------------------------
    # Process swings
    # --------------------------------------------------------

    for (
        index,
        point_type,
        price,
    ) in points:

        current_close = float(
            df.iloc[index]["close"]
        )

        # ====================================================
        # HIGH STRUCTURE
        # ====================================================

        if point_type == "HIGH":

            if previous_high is not None:

                if price > previous_high:

                    events.append(
                        StructureEvent(
                            index=index,
                            event="HH",
                            direction="BULLISH",
                            price=price,
                        )
                    )

                else:

                    events.append(
                        StructureEvent(
                            index=index,
                            event="LH",
                            direction="BEARISH",
                            price=price,
                        )
                    )

            previous_high = price

        # ====================================================
        # LOW STRUCTURE
        # ====================================================

        elif point_type == "LOW":

            if previous_low is not None:

                if price > previous_low:

                    events.append(
                        StructureEvent(
                            index=index,
                            event="HL",
                            direction="BULLISH",
                            price=price,
                        )
                    )

                else:

                    events.append(
                        StructureEvent(
                            index=index,
                            event="LL",
                            direction="BEARISH",
                            price=price,
                        )
                    )

            previous_low = price

        # ====================================================
        # BREAK OF STRUCTURE / CHOCH
        # ====================================================

        if (
            previous_high is not None
            and current_close > previous_high
        ):

            event_name = (
                "CHOCH"
                if trend == "BEARISH"
                else "BOS"
            )

            events.append(
                StructureEvent(
                    index=index,
                    event=event_name,
                    direction="BULLISH",
                    price=current_close,
                )
            )

            trend = "BULLISH"

        if (
            previous_low is not None
            and current_close < previous_low
        ):

            event_name = (
                "CHOCH"
                if trend == "BULLISH"
                else "BOS"
            )

            events.append(
                StructureEvent(
                    index=index,
                    event=event_name,
                    direction="BEARISH",
                    price=current_close,
                )
            )

            trend = "BEARISH"

    return events


# ============================================================
# BACKWARD-COMPATIBLE API
# ============================================================

def analyze_market_structure(
    df: pd.DataFrame,
    strength: int = 3,
) -> list[StructureEvent]:
    """
    Backward-compatible alias for analyze_structure().

    Older tests and callers use:

        analyze_market_structure()

    Newer code uses:

        analyze_structure()

    Both intentionally use the same implementation so there
    is only one market-structure engine to maintain.
    """

    return analyze_structure(
        df,
        strength=strength,
    )


# ============================================================
# SIMPLE STRUCTURE SUMMARY
# ============================================================

def summarize_structure(
    events: list[StructureEvent],
) -> dict[str, Any]:
    """
    Summarize the latest structure events.

    This is optional for callers; signal_engine.py can
    continue using find_swing_points() and analyze_structure().
    """

    summary: dict[str, Any] = {
        "trend": None,
        "latest_event": None,
        "latest_direction": None,
        "bullish_events": 0,
        "bearish_events": 0,
        "bos_count": 0,
        "choch_count": 0,
    }

    for event in events:

        if event.direction == "BULLISH":
            summary["bullish_events"] += 1

        elif event.direction == "BEARISH":
            summary["bearish_events"] += 1

        if event.event == "BOS":
            summary["bos_count"] += 1

        elif event.event == "CHOCH":
            summary["choch_count"] += 1

        summary["latest_event"] = event.event
        summary["latest_direction"] = event.direction

        if event.direction == "BULLISH":
            summary["trend"] = "BULLISH"

        elif event.direction == "BEARISH":
            summary["trend"] = "BEARISH"

    return summary