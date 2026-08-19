from dataclasses import dataclass
from typing import List
import pandas as pd


# ==========================================================
# Order Block Model
# ==========================================================

@dataclass
class OrderBlock:

    index: int

    direction: str

    high: float

    low: float

    price: float



# ==========================================================
# Detector
# ==========================================================

class OrderBlockDetector:


    def __init__(self):

        pass



    # ------------------------------------------------------
    # Detect Order Blocks
    # ------------------------------------------------------

    def detect(
        self,
        df: pd.DataFrame
    ) -> List[OrderBlock]:


        blocks = []


        if len(df) < 5:

            return blocks



        for i in range(2, len(df)-1):


            current = df.iloc[i]

            previous = df.iloc[i-1]

            next_candle = df.iloc[i+1]



            # ==============================================
            # Bullish Order Block
            #
            # Last bearish candle before strong move up
            # ==============================================

            if (

                previous["close"] < previous["open"]

                and

                next_candle["close"] > current["high"]

            ):


                blocks.append(

                    OrderBlock(

                        index=i,

                        direction="BULLISH",

                        high=float(previous["high"]),

                        low=float(previous["low"]),

                        price=float(previous["low"])

                    )

                )



            # ==============================================
            # Bearish Order Block
            #
            # Last bullish candle before strong move down
            # ==============================================


            if (

                previous["close"] > previous["open"]

                and

                next_candle["close"] < current["low"]

            ):


                blocks.append(

                    OrderBlock(

                        index=i,

                        direction="BEARISH",

                        high=float(previous["high"]),

                        low=float(previous["low"]),

                        price=float(previous["high"])

                    )

                )



        return blocks





# ==========================================================
# Public Function
# ==========================================================

def detect_order_blocks(
    df: pd.DataFrame
):

    detector = OrderBlockDetector()

    return detector.detect(df)