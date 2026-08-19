from dataclasses import dataclass
from typing import List

from analytics.market_structure import SwingPoint


@dataclass
class StructureEvent:
    index: int
    event: str          # BOS or CHOCH
    direction: str      # BULLISH or BEARISH
    broken_price: float


def detect_bos_choch(swings: List[SwingPoint]) -> List[StructureEvent]:
    """
    Detect Break of Structure (BOS) and Change of Character (CHOCH).

    Rules:

    BOS
        Uptrend:
            Higher High after Higher Low.

        Downtrend:
            Lower Low after Lower High.

    CHOCH
        Uptrend -> Lower Low

        Downtrend -> Higher High
    """

    events: List[StructureEvent] = []

    highs = [s for s in swings if s.kind == "HIGH"]
    lows = [s for s in swings if s.kind == "LOW"]

    trend = None

    h = 1
    l = 1

    while h < len(highs) and l < len(lows):

        previous_high = highs[h - 1]
        current_high = highs[h]

        previous_low = lows[l - 1]
        current_low = lows[l]

        # -------------------------
        # Detect trend
        # -------------------------

        if (
            current_high.price > previous_high.price
            and current_low.price > previous_low.price
        ):
            trend = "UP"

        elif (
            current_high.price < previous_high.price
            and current_low.price < previous_low.price
        ):
            trend = "DOWN"

        # -------------------------
        # BOS
        # -------------------------

        if trend == "UP":

            if current_high.price > previous_high.price:

                events.append(
                    StructureEvent(
                        index=current_high.index,
                        event="BOS",
                        direction="BULLISH",
                        broken_price=previous_high.price,
                    )
                )

            if current_low.price < previous_low.price:

                events.append(
                    StructureEvent(
                        index=current_low.index,
                        event="CHOCH",
                        direction="BEARISH",
                        broken_price=previous_low.price,
                    )
                )

                trend = "DOWN"

        elif trend == "DOWN":

            if current_low.price < previous_low.price:

                events.append(
                    StructureEvent(
                        index=current_low.index,
                        event="BOS",
                        direction="BEARISH",
                        broken_price=previous_low.price,
                    )
                )

            if current_high.price > previous_high.price:

                events.append(
                    StructureEvent(
                        index=current_high.index,
                        event="CHOCH",
                        direction="BULLISH",
                        broken_price=previous_high.price,
                    )
                )

                trend = "UP"

        h += 1
        l += 1

    return events