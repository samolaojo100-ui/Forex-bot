from dataclasses import dataclass
from typing import List
import pandas as pd



# ==========================================================
# Order Block
# ==========================================================

@dataclass
class OrderBlock:

    index: int

    direction: str

    high: float

    low: float

    open: float

    close: float



# ==========================================================
# Detector
# ==========================================================

class OrderBlockDetector:


    def __init__(
        self,
        impulse_multiplier=1.5,
        lookback=100
    ):

        self.impulse_multiplier = impulse_multiplier

        self.lookback = lookback



    def detect(
        self,
        df: pd.DataFrame
    ) -> List[OrderBlock]:


        blocks = []


        if len(df) < 25:

            return blocks



        start = max(
            1,
            len(df) - self.lookback
        )



        body_sizes = (
            df["close"] -
            df["open"]
        ).abs()



        avg_body = (
            body_sizes
            .rolling(20)
            .mean()
        )



        for i in range(start, len(df)-1):


            current = df.iloc[i]

            next_candle = df.iloc[i+1]



            average = avg_body.iloc[i]



            if pd.isna(average):

                continue



            next_body = abs(
                next_candle["close"]
                -
                next_candle["open"]
            )



            # ===================================
            # Bullish Order Block
            # ===================================

            if (

                current["close"]
                <
                current["open"]

                and

                next_candle["close"]
                >
                next_candle["open"]

                and

                next_body
                >
                average * self.impulse_multiplier

            ):


                blocks.append(

                    OrderBlock(

                        index=i,

                        direction="BULLISH",

                        high=float(
                            current["high"]
                        ),

                        low=float(
                            current["low"]
                        ),

                        open=float(
                            current["open"]
                        ),

                        close=float(
                            current["close"]
                        )

                    )

                )



            # ===================================
            # Bearish Order Block
            # ===================================

            elif (

                current["close"]
                >
                current["open"]

                and

                next_candle["close"]
                <
                next_candle["open"]

                and

                next_body
                >
                average * self.impulse_multiplier

            ):


                blocks.append(

                    OrderBlock(

                        index=i,

                        direction="BEARISH",

                        high=float(
                            current["high"]
                        ),

                        low=float(
                            current["low"]
                        ),

                        open=float(
                            current["open"]
                        ),

                        close=float(
                            current["close"]
                        )

                    )

                )



        return blocks




# ==========================================================
# Public Function
# ==========================================================

def detect_order_blocks(
    df: pd.DataFrame
):

    detector = OrderBlockDetector(
        lookback=100
    )

    return detector.detect(df)